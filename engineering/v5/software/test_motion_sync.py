"""Observe the real single-writer path using a controlled link and clock, without GPIO or USB."""
import json
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from drive.control import Controller, Refused
from drive.ipc import Service, call, dispatch
from drive.link import LinkFault, Simulation
from drive.planner import calibration, library
from server import create_app, DEFAULT_ORIGIN
from store import connect, init, issue_pairing


PLANS = library(calibration())


class PausedLink(Simulation):
    """Pause one pending P so no browser timing or hardware assumptions enter assertions."""
    def __init__(self, hardware):
        super().__init__()
        self.hardware = hardware
        self.clock_s = 123_456.125
        self.release = threading.Event()
        self.waiting = threading.Event()
        self.acknowledged = []
        self.fail = False

    def send(self, kind, pulses=()):
        if kind == 'P' and len(self.acknowledged) == 33:
            self.waiting.set()
            if not self.release.wait(4) or self.fail:
                raise LinkFault('ACK_TIMEOUT')
        super().send(kind, pulses)
        if kind == 'P':
            self.clock_s += .003
            self.acknowledged.append((round(self.clock_s*1000, 3), pulses))


class Sync(unittest.TestCase):
    def make(self, hardware=False):
        link = PausedLink(hardware)
        control = Controller(link, PLANS, clock=lambda:link.clock_s)
        self.addCleanup(control.close)
        self.addCleanup(link.release.set)

        def advance(delay):
            link.clock_s += delay
            return control.cancel.is_set()
        control.cancel.wait = advance
        return control

    def ready(self, control):
        self.assertTrue(control.link.waiting.wait(2))
        data = dispatch(control, {'command':'motion'})
        self.assertEqual(data['phase'], 'playing')
        self.assertEqual(data['done'], 33)
        self.assertFalse(data['stale'])
        self.assertTrue(data['run'])
        self.assertEqual(len(data['samples']), 12)
        self.assertEqual([row[0] for row in data['samples']],
                         [ms for ms, _ in control.link.acknowledged[-12:]])
        self.assertEqual(data['now_ms'] - data['samples'][-1][0], 17)
        self.assertEqual(data['samples'][-1][1:], [round(a,4) for a in control.last.degrees])
        self.assertEqual(len(data['samples'][-1]), 5)
        self.assertLess(len(json.dumps(data).encode('ascii')) + 1, 2048)
        self.assertNotIn('ticket', data)
        return data

    def finish(self, control, expected):
        control.link.release.set()
        control.worker.join(2)
        self.assertFalse(control.worker.is_alive())
        data = control.motion()
        self.assertEqual(data['result'], expected)
        self.assertEqual(data['phase'], 'fault' if expected == 'fault' else 'idle')
        self.assertEqual(data['stale'], expected == 'fault')
        self.assertEqual(data['samples'], [])
        self.assertIsNone(control.link.previous)

    def test_simulator_exact_delivered_samples_and_no_replay(self):
        c = self.make()
        self.assertEqual(c.motion()['samples'], [])
        ticket = c.status()['ticket']
        c.start('wag', ticket)
        data = self.ready(c)
        self.assertEqual(data['mode'], 'simulation')
        self.assertEqual(data['frames'], len(PLANS['wag']))
        self.assertEqual([row[1:] for row in data['samples']],
                         [[round(x,4) for x in f.degrees] for f in PLANS['wag'][21:33]])
        self.assertEqual([p for _, p in c.link.acknowledged], [f.pulses for f in PLANS['wag'][:33]])
        data['samples'][0][1] = 100
        self.assertEqual(c.motion()['samples'][0][1], 0.)
        self.finish(c, 'done')
        c.link.clock_s += 1
        c.link.acknowledged.clear()
        c.link.waiting.clear()
        c.link.release.clear()
        c.start('wag', c.status()['ticket'])
        newer = self.ready(c)
        self.assertNotEqual(newer['run'], data['run'])
        self.assertGreater(newer['samples'][0][0], data['now_ms'])
        self.finish(c, 'done')

    def test_sensor_and_arrival_use_same_stream(self):
        for action in ('pet','look','greet'):
            with self.subTest(action=action):
                c = self.make()
                if action == 'pet':
                    dispatch(c, dict(command='touch'))
                elif action == 'look':
                    dispatch(c, dict(command='face', x=.8, y=.22))
                else:
                    c.start('greet', arrival_at=time.time())
                self.assertEqual(self.ready(c)['action'], action)
                self.finish(c, 'done')

    def test_simulation_shortcut_rejects_valid_usb_ticket_without_writes(self):
        c = self.make(True)
        ticket = c.allow('dashboard', 10)['ticket']
        with patch.object(c.link, 'send') as write:
            with self.assertRaises(Refused):
                dispatch(c, dict(command='simulate', action='greet', ticket=ticket))
            write.assert_not_called()
        self.assertIsNone(c.worker)
        self.assertEqual(c.status()['ticket'], ticket)

    def test_simulation_shortcut_only_greets_once_and_obeys_busy_cooldown(self):
        c = self.make()
        request = dict(command='simulate', action='greet', ticket=c.status()['ticket'])
        for invalid in (dict(request, action='turn'), dict(request, ticket=''),
                        dict(request, arrival_at=time.time()), dict(request, mode='simulation')):
            with self.assertRaises(Refused):
                dispatch(c, invalid)
        self.assertIsNone(c.worker)
        dispatch(c, request)
        self.assertEqual(self.ready(c)['action'], 'greet')
        with self.assertRaises(Refused):
            dispatch(c, request)
        self.finish(c, 'done')
        with self.assertRaises(Refused):
            dispatch(c, dict(request, ticket=c.ticket))
        c.link.clock_s += 1
        self.assertTrue(c.status()['manual'])
        with self.assertRaises(Refused):
            dispatch(c, request)
        self.assertEqual(len(c.link.acknowledged), len(PLANS['greet']))

    def test_rejected_packet_never_enters_usb_trace(self):
        c = self.make(True)
        ticket = c.allow('dashboard', 10)['ticket']
        c.link.fail = True
        c.start('tilt', ticket)
        trace = self.ready(c)
        self.assertEqual(trace['mode'], 'usb')
        self.assertNotIn(ticket, json.dumps(trace))
        self.finish(c, 'fault')
        self.assertEqual(c.motion()['done'], 33)
        self.assertEqual(c.status()['error'], 'ACK_TIMEOUT')

    def test_stop_hides_motion_before_late_ack(self):
        c = self.make(True)
        c.start('nod', c.allow('dashboard', 10)['ticket'])
        self.ready(c)
        c.stop()
        self.assertEqual(c.motion()['phase'], 'stopping')
        self.assertEqual(c.motion()['samples'], [])
        self.finish(c, 'stopped')
        self.assertEqual(c.motion()['done'], 34)

    def test_stale_data_and_malformed_requests_cannot_change_motion(self):
        c = self.make()
        c.start('turn', c.status()['ticket'])
        self.ready(c)
        c.link.clock_s += .16
        self.assertTrue(c.motion()['stale'])
        self.assertEqual(c.motion()['samples'], [])
        with self.assertRaises(Refused):
            dispatch(c, dict(command='motion', action='stop'))
        self.assertEqual(c.phase, 'playing')
        c.stop()
        self.finish(c, 'stopped')

    def test_offline_or_old_motor_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = init(tmp)
            data = call(path, 'motion')
            self.assertTrue(data['stale'])
            self.assertEqual(data['phase'], 'offline')
            self.assertEqual(data['samples'], [])
            with patch('drive.ipc.socket.socket'), patch('drive.ipc.message', return_value={'refused':'old'}):
                self.assertEqual(call(path, 'motion')['mode'], 'offline')

    def test_authenticated_read_only_http_to_ipc(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = init(folder.name)
        c = self.make(True)
        service = Service(path, c)
        done = threading.Event()
        thread = threading.Thread(target=service.run, args=(done,))
        thread.start()
        self.addCleanup(service.server_close)
        self.addCleanup(thread.join, 1)
        self.addCleanup(done.set)
        app = create_app(folder.name, DEFAULT_ORIGIN).test_client()
        opts = dict(base_url=DEFAULT_ORIGIN, headers={'Origin':DEFAULT_ORIGIN,'X-Maltese-UI':'1'})
        url = '/api/motion'
        self.assertEqual(app.get(url, **opts).status_code, 401)
        with connect(path, True) as db:
            code = issue_pairing(db)
        self.assertEqual(app.post('/api/login', json=dict(code=code), **opts).status_code, 200)
        ticket = c.allow('dashboard', 10)['ticket']
        self.assertEqual(app.post(url, json=dict(action='wag'), **opts).status_code, 405)
        self.assertEqual(app.post('/api/simulate', json=dict(ticket=ticket), **opts).status_code, 409)
        self.assertEqual(app.post('/api/simulate', json=dict(ticket=ticket, action='greet'),
                                  **opts).status_code, 400)
        self.assertEqual(app.get(url, **opts).json['phase'], 'idle')
        self.assertIsNone(c.worker)
        self.assertEqual(c.status()['ticket'], ticket)
        c.start('tilt', ticket)
        snapshot = self.ready(c)
        response = app.get(url, **opts)
        self.assertTrue(response.cache_control.no_store)
        self.assertEqual(response.json, snapshot)
        c.stop()
        self.finish(c, 'stopped')
        self.assertEqual(app.get(url, **opts).json['samples'], [])


if __name__ == '__main__':
    unittest.main()
