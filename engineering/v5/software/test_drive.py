"""No GPIO, USB hardware or real credential store. An optional C++ compiler exercises a PTY."""
import copy
import csv
import json
import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile
import threading
import time
import unittest

from drive.control import Controller, Refused
from drive.ipc import Arrivals, Service, call, claim
from drive.link import LinkFault, SerialLink, Simulation, packet, ack
from drive.planner import (ACTIONS, AXES, EXAMPLE, LIMITS, RATIO, HZ, calibration,
                           frame, greeting, library, plan, ZERO)
from server import create_app, DEFAULT_ORIGIN
from store import connect, init, issue_pairing, presence

HERE = Path(__file__).resolve().parent
AX = calibration()
PLANS = library(AX)


class Recorder(Simulation):
    hardware = True

    def __init__(self):
        super().__init__()
        self.frames = []
        self.fail = None

    def send(self, kind, pulses=()):
        self.frames.append((kind, pulses))
        if self.fail == kind:
            raise LinkFault('TEST_FAILED')
        super().send(kind, pulses)


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = init(self.root)
        self.link = Recorder()
        self.ctrl = Controller(self.link, PLANS)
        self.addCleanup(self.ctrl.close)

    def arm(self):
        return self.ctrl.allow('dashboard', 30)['ticket']

    def finish(self):
        self.ctrl.worker.join(3)
        self.assertFalse(self.ctrl.worker.is_alive())


class Planning(Base):
    def test_harness(self):
        with (HERE.parent/'economy/electrical/pwm.csv').open() as f:
            table = list(csv.DictReader(f))
        self.assertEqual([r['role'] for r in table], list(AXES))
        self.assertEqual([r['channel'] for r in table], ['PWM0','PWM1','PWM2','PWM3'])
        self.assertTrue(all(int(r['frequency_hz']) == HZ for r in table))
        self.assertEqual(frame(AX,[1,1,1,1]).pulses, (1476,1488,1506,1506))
        self.assertEqual(RATIO, (4,2,1,1))

    def test_envelopes_and_neutral(self):
        self.assertEqual(len(list(greeting())), 526)
        for name, seq in PLANS.items():
            self.assertEqual(seq[0].degrees, ZERO)
            self.assertEqual(seq[-1].degrees, ZERO)
            for before, after in zip(seq,seq[1:]):
                self.assertTrue(all(abs(x)<=y for x,y in zip(after.degrees,LIMITS)))
                self.assertTrue(all(abs(x-y)<=12 for x,y in zip(before.pulses,after.pulses)))
        with (HERE/'drive/preview.csv').open() as f:
            exported = list(csv.DictReader(f))
        self.assertEqual(len(exported), sum(map(len, PLANS.values())))
        for row in exported:
            pulses = PLANS[row['action']][round(float(row['time_s'])*HZ)].pulses
            self.assertEqual(pulses, tuple(int(row[f'pwm{i}_us']) for i in range(4)))

    def test_invalid_inputs(self):
        for bad in (float('nan'), float('inf'), -4.001, 5):
            with self.assertRaises(ValueError):
                frame(AX,(bad,0,0,0))
        with self.assertRaises(ValueError):
            plan(((1490,1500,1510,-6),*AX[1:]),'nod')
        with self.assertRaises(ValueError):
            calibration(hardware=True)
        p = self.root/'example.json'
        template = json.loads(EXAMPLE.read_text())
        template['interlock_tested'] = True
        for axis in template['axes'].values():
            axis['verified'] = True
        p.write_text(json.dumps(template))
        self.assertEqual(calibration(p, True), AX)
        for key,value in (('verified',False),('verified',1),('center_us',1600),('min_us',500),
                          ('direction',True),('us_per_motor_deg',float('nan')),('max_us',2300)):
            d=copy.deepcopy(template)
            d['axes']['pitch'][key] = value
            p.write_text(json.dumps(d))
            with self.assertRaises(ValueError):
                calibration(p,True)

    def test_strict_ack(self):
        self.assertEqual(packet('123456789'),b'123456789*29B1\n')
        good = packet('K,8,ARMED')
        ack(good, 8, 'ARMED')
        for data in (good + good, good[:-2]+b'Q\n',packet('K,9,ARMED'),
                     packet('K,8,DISARMED'), packet('E,8,INTERLOCK')):
            with self.assertRaises(LinkFault):
                ack(data, 8, 'ARMED')


class Safety(Base):
    def test_default_locked_and_permit_expiry(self):
        self.assertEqual([k for k,_ in self.link.frames], ['D'])
        with self.assertRaises(Refused):
            self.ctrl.start('nod','')
        now = [100.]
        self.ctrl.clock = lambda:now[0]
        ticket = self.arm()
        now[0] += 30.
        with self.assertRaises(Refused):
            self.ctrl.start('nod',ticket)
        self.assertFalse(self.ctrl.status()['manual'])

    def test_single_use_stop_and_no_queue(self):
        ticket = self.arm()
        self.ctrl.start('turn',ticket)
        time.sleep(.1)
        with self.assertRaises(Refused):
            self.ctrl.start('wag',ticket)
        self.ctrl.stop()
        self.finish()
        self.assertEqual(self.ctrl.status()['result'],'stopped')
        self.assertIn('P',[k for k,_ in self.link.frames])
        self.assertEqual(self.link.frames[-1][0],'D')
        self.assertFalse(self.ctrl.status()['manual'])
        with self.assertRaises(Refused):
            self.ctrl.start('wag',ticket)

    def test_fault_latched(self):
        self.link.fail='P'
        self.ctrl.start('wag',self.arm())
        self.finish()
        self.assertEqual(self.ctrl.status()['error'],'TEST_FAILED')
        self.assertEqual(self.link.frames[-1][0],'D')
        with self.assertRaises(Refused):
            self.arm()

    def test_stop_ack_is_required(self):
        self.ctrl.start('wag', self.arm())
        time.sleep(.06)
        self.link.fail='D'
        self.ctrl.stop()
        self.finish()
        self.assertEqual(self.ctrl.status()['error'],'STOP_UNCONFIRMED')

    def test_no_stale_or_duplicate_arrival(self):
        with connect(self.path,True) as db:
            presence(db,'home','ble')
        arrivals = Arrivals(self.path)
        self.ctrl.allow('arrival',15)
        arrivals.poll(self.ctrl)
        self.assertIsNone(self.ctrl.worker)
        with connect(self.path,True) as db:
            self.assertFalse(presence(db,'home','phone'))
        arrivals.poll(self.ctrl)
        self.assertIsNone(self.ctrl.worker)
        with connect(self.path,True) as db:
            self.assertTrue(presence(db,'away','phone'))
            self.assertTrue(presence(db,'home','ble'))
        arrivals.poll(self.ctrl)
        worker = self.ctrl.worker
        self.assertIsNotNone(worker)
        self.assertEqual(self.ctrl.action,'greet')
        self.ctrl.stop()
        self.finish()
        arrivals.poll(self.ctrl)
        self.assertIs(worker,self.ctrl.worker)

    def test_no_stale_after_enable(self):
        arrivals = Arrivals(self.path)
        with connect(self.path,True) as db:
            presence(db,'home','phone')
        self.ctrl.allow('arrival', 30)
        arrivals.poll(self.ctrl)
        self.assertIsNone(self.ctrl.worker)

    def test_lock_and_offline(self):
        self.assertEqual(call(self.path)['mode'],'offline')
        with self.assertRaises(Refused):
            call(self.path, 'stop')
        with claim(self.path):
            with self.assertRaises(Refused):
                claim(self.path)


class Api(Base):
    def setUp(self):
        super().setUp()
        self.web = create_app(self.root, DEFAULT_ORIGIN).test_client()
        self.opts = dict(base_url=DEFAULT_ORIGIN, headers={'Origin':DEFAULT_ORIGIN,'X-Maltese-UI':'1'})
        self.server = Service(self.path,self.ctrl)
        done = threading.Event()
        t = threading.Thread(target=self.server.run,args=(done,))
        t.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(t.join,1)
        self.addCleanup(done.set)

    def test_session_gates_allowlist_and_stop(self):
        def post(data):
            return self.web.post('/api/drive',json=data,**self.opts)
        self.assertEqual(post({'action':'stop'}).status_code,401)
        with connect(self.path,True) as db:
            code=issue_pairing(db)
        self.web.post('/api/login',json={'code':code},**self.opts)
        self.assertEqual(self.web.post('/api/drive',json={'action':'stop'},base_url=DEFAULT_ORIGIN).status_code,403)
        for payload in ({'action':'allow'}, {'action':'pwm','pulses':[900]*4}, {'action':'wag'},
                        {'action':'stop','n':1}, {'action':['wag']}):
            self.assertEqual(post(payload).status_code,400)
        ticket = self.arm()
        self.assertEqual(self.web.get('/api/drive', **self.opts).json['ticket'],ticket)
        request = dict(action='tilt',ticket=ticket)
        self.assertEqual(post(request).status_code,202)
        self.assertEqual(post(request).status_code,409)
        self.assertEqual(post({'action':'stop'}).status_code,200)
        self.finish()
        self.assertEqual(call(self.path)['result'],'stopped')


@unittest.skipUnless(shutil.which('c++'), 'C++ compiler required for the native firmware emulator')
class Firmware(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.exe = str(Path(folder.name)/'host')
        subprocess.run(['c++','-std=c++17','-O2',str(HERE/'firmware/host.cpp'),'-o',cls.exe],check=True)

    def start(self, enabled=True):
        master, slave = pty.openpty()
        self.addCleanup(os.close,master)
        self.addCleanup(os.close,slave)
        link = SerialLink(os.ttyname(slave))
        self.addCleanup(link.close)
        cmd = [self.exe] + (['--enable','--interlock-ok'] if enabled else [])
        proc = subprocess.Popen(cmd,stdin=master,stdout=master)
        self.addCleanup(proc.wait,2)
        self.addCleanup(proc.terminate)
        # Wait for explicit simulator startup before measuring USB deadlines. Cold
        # executable verification on macOS can take seconds. No real USB retries.
        link.port.write(packet('D,0'))
        link.port.timeout = 6.
        try:
            ack(link.port.readline(64), 0, 'DISARMED')
        finally:
            link.port.timeout = 0
        return link

    def test_physical_gate(self):
        link = self.start(False)
        link.send('D')
        with self.assertRaisesRegex(LinkFault,'INTERLOCK'):
            link.send('A',(1500,)*4)

    def test_timeout_and_recovery(self):
        link = self.start()
        link.seq = 65534
        link.send('D')
        link.send('A',(1500,)*4)
        self.assertEqual(link.seq,0)
        time.sleep(.25)
        with self.assertRaisesRegex(LinkFault,'TIMEOUT'):
            link.send('P',(1500,)*4)
        link.send('D')
        link.send('A',(1500,)*4)
        with self.assertRaisesRegex(LinkFault,'STEP'):
            link.send('P',(1521,)*4)
        link.send('D')

    def test_face_event_through_firmware(self):
        from senses.filters import profile
        config = dict(profile(),camera_verified=True)
        control = Controller(self.start(),PLANS,axes=AX,config=config,camera=True)
        self.addCleanup(control.close)
        def sample():
            control.senses.sample('look',(.78,.31),time.monotonic())
        sample()
        control.allow('look',5)
        for _ in range(3):
            sample()
        deadline = time.monotonic()+4
        while control.worker.is_alive() and time.monotonic() < deadline:
            sample()
            time.sleep(.08)
        self.assertEqual(control.action,'look')
        self.assertEqual(control.result,'done',control.status())
        self.assertEqual(control.done,102)
        self.assertEqual(control.permit,'')

    def test_whole_gesture(self):
        control = Controller(self.start(),PLANS)
        self.addCleanup(control.close)
        control.start('nod',control.allow('dashboard',10)['ticket'])
        control.worker.join(4.)
        status = control.status()
        self.assertEqual(status['done'],len(PLANS['nod']),status)
        self.assertEqual(status['result'],'done',status)
        self.assertEqual(status['phase'],'idle')
