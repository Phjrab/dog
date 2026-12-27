"""Quiet mode across the shared store, drive owner, sensor workers and console."""
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime
from unittest.mock import patch

import voice
from drive.control import Controller, Refused
from drive.ipc import Arrivals, Service, dispatch
from drive.link import Simulation
from drive.planner import calibration, library
from senses.filters import profile
from store import connect, init, put


AXES = calibration()
PLANS = library(AXES)


class HardwareStub(Simulation):
    hardware = True


class QuietDrive(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = init(folder.name)

    def make(self, physical=False, **options):
        config = dict(profile(), camera_verified=True, touch_verified=True)
        control = Controller(HardwareStub() if physical else Simulation(), PLANS,
                             config=config, axes=AXES, **options)
        self.addCleanup(control.close)
        return control

    def quiet(self, enabled):
        with connect(self.path, True) as db:
            put(db, quiet_now=int(enabled))

    def arrival(self):
        # Commit even a legacy/in-flight arrival to verify the drive's own gate.
        with connect(self.path, True) as db:
            put(db, presence='home', arrival_ns=time.time_ns())

    def test_quiet_on_service_start_and_no_replay(self):
        self.quiet(True)
        control = self.make()
        with Service(self.path, control) as service:
            self.assertFalse(control.status()['arrival'])
            self.assertFalse(any(control.senses.status()['ready'].values()))
            for cmd in (dict(command='touch'), dict(command='face', x=.95, y=.3)):
                self.assertEqual(dispatch(control, cmd)['outcome'], 'blocked')
            self.arrival()
            service.arrivals.poll(control)
            self.quiet(False)
            service.arrivals.poll(control)
            self.assertIsNone(control.worker)
            self.assertTrue(control.status()['arrival'])
            self.arrival()
            service.arrivals.poll(control)
            self.assertEqual(control.action, 'greet')

    def test_schedule_gates_motion_across_midnight(self):
        monitor = Arrivals(self.path)
        control = self.make()
        with connect(self.path, True) as db:
            put(db, quiet_enabled=1, quiet_start='22:00', quiet_end='07:00')
        with patch('routines.datetime') as clock:
            for day, hour, minute, quiet in ((1, 21, 59, False), (1, 22, 0, True),
                                             (2, 6, 59, True), (2, 7, 0, False)):
                clock.now.return_value = datetime(2026, 1, day, hour, minute)
                monitor.poll(control)
                self.assertEqual(control.status()['arrival'], not quiet)
                self.assertEqual(control.senses.status()['ready']['pet'], not quiet)

    def test_auto_permits_revoked_but_manual_and_stop_work(self):
        monitor = Arrivals(self.path)
        for source in ('arrival', 'look', 'pet'):
            with self.subTest(source=source):
                control = self.make(physical=True, camera=True, gpio=True)
                # No hardware, simulate a clean released input for 250 ms.
                now = [1.0]
                control.clock = lambda: now[0]
                for _ in range(6):
                    now[0] += .05
                    control.senses.sample('pet', False, now[0])
                    control.senses.sample('look', None, now[0])
                control.allow(source, 5)
                self.quiet(True)
                monitor.poll(control)
                self.assertEqual(control.permit, '')
                with self.assertRaisesRegex(Refused, '조용한'):
                    control.allow(source, 5)
                self.quiet(False)
                monitor.poll(control)
                self.assertEqual(control.permit, '')
                ticket = control.allow('dashboard', 5)['ticket']
                self.quiet(True)
                monitor.poll(control)
                control.start('greet', ticket)
                control.stop()
                control.worker.join(1)
                self.assertEqual(control.result, 'stopped')
                self.assertIsNone(control.link.previous)
                self.quiet(False)

    def test_no_pending_touch_or_face_when_schedule_ends(self):
        now = [1.0]
        control = self.make(camera=True, gpio=True, clock=lambda: now[0])
        control.set_quiet(True)

        def sample(name, value, count):
            for _ in range(count):
                now[0] += .05 if name == 'pet' else .02
                control.senses.sample(name, value, now[0])

        sample('pet', False, 6)
        sample('pet', True, 3)
        self.assertTrue(control.senses.contact.pressed)
        sample('look', (.95, .3), 2)
        control.set_quiet(False)
        sample('look', (.95, .3), 1)
        sample('pet', False, 6)
        self.assertIsNone(control.worker)
        self.assertFalse(control.senses.fault)
        self.assertFalse(control.senses.contact.pressed)

    def test_read_failure_blocks_automation_and_discards_arrival(self):
        monitor = Arrivals(self.path)
        control = self.make()
        self.arrival()
        with patch.object(monitor, 'read', side_effect=sqlite3.OperationalError):
            monitor.poll(control)
        self.assertTrue(control.status()['quiet'])
        monitor.poll(control)
        self.assertFalse(control.status()['quiet'])
        self.assertIsNone(control.worker)

    def test_active_gesture_reaches_normal_disarm(self):
        control = self.make()
        control.plans = {'greet': PLANS['center'][:3]}
        control.start('greet', arrival_at=time.time())
        control.set_quiet(True)
        control.worker.join(1)
        self.assertEqual(control.result, 'done')
        self.assertIsNone(control.link.previous)

    def test_console_rechecks_before_speaking(self):
        def reply(db, prompt, *args, **kwargs):
            self.quiet(prompt == '밤')
            return dict(reply=prompt, id=0, engine='test')

        with (patch('sys.argv', ['voice.py', '--speak']), patch('voice.os.umask'),
              patch('voice.init', return_value=self.path), patch('voice.speech_config'),
              patch('voice.shutil.which', return_value='/dummy'), patch('builtins.print'),
              patch('builtins.input', side_effect=['밤', '낮', '/quit']),
              patch('voice.talk', side_effect=reply), patch('voice.speak') as speak):
            voice.main()
            speak.assert_called_once_with('낮')


if __name__ == '__main__':
    unittest.main()
