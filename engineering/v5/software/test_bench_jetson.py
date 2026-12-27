"""Portable benchmark tests with no devices or pre-existing service."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bench_jetson as bench
from drive.link import LinkFault
from drive.planner import calibration, plan


class JetsonBench(unittest.TestCase):
    def test_linux_readings_and_missing_fields(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            self.assertEqual(bench.sensors(root), dict(temperature_c={}, available_mib=None))
            self.assertIsNone(bench.cpu_counters(root))
            proc = root / 'proc'
            proc.mkdir()
            (proc/'meminfo').write_text('MemFree: 317 kB\nMemAvailable: 4096 kB\n')
            (proc/'stat').write_text('cpu 10 20 12 15 6 8 9 11 12 13\ncpu0 1 1 1 1 1')
            self.assertEqual(bench.cpu_counters(root), (91, 21))
            for i, (name, raw) in enumerate([('cpu', '42750'), ('gpu', '-256000'),
                                             ('soc', 'n/a'), ('cpu', '41000')]):
                zone = root/'sys/class/thermal'/f'thermal_zone{i}'
                zone.mkdir(parents=True)
                (zone/'type').write_text(name+'\n')
                (zone/'temp').write_text(raw+'\n')
            self.assertEqual(bench.sensors(root), dict(temperature_c={'cpu':42.75}, available_mib=4))

    def test_cpu_deltas_and_counter_reset(self):
        self.assertEqual(bench.busy((40,10), (60,25)),25)
        for measurement in [None, (40,10), (12,5), (50,9), (50,21)]:
            self.assertIsNone(bench.busy((40,10), measurement))

    def test_intervals_and_jitter(self):
        self.assertIsNone(bench.timing([0])['interval_ms'])
        self.assertEqual(bench.distribution(range(1,21))['p95'],19)
        result = bench.timing([2.0, 2.020, 2.037, 2.064])
        self.assertEqual(result['intervals_over_25ms'],1)
        self.assertEqual(result['abs_jitter_ms']['maximum'],7)
        self.assertEqual(result['interval_ms']['maximum'],27)
        self.assertEqual(result['ack_frames'],4)

    def test_pulse_timestamp_only_on_success(self):
        link = bench.ClockedSimulation()
        self.assertFalse(link.hardware)
        link.send('A', (1500,)*4)
        with self.assertRaises(LinkFault):
            link.send('P', (1900,)*4)
        link.send('P', (1501,)*4)
        link.send('D')
        self.assertEqual(len(link.stamps),1)

    def test_comparison_requires_both_passes_and_fresh_samples(self):
        success = dict(complete=True, unavailable=0, stale_motion=0, polls={'motion':{'count':3}})
        with patch.object(bench, 'trial', return_value=success) as trial:
            result = bench.run(True)
            self.assertTrue(result['ok'])
            self.assertEqual(result['frames'],len(plan(calibration(),'nod')))
            self.assertEqual([c.args[2] for c in trial.call_args_list], [False,True])
        for change in [dict(complete=False),dict(unavailable=1),dict(stale_motion=1),
                       dict(polls={'motion':{'count':0}})]:
            with patch.object(bench,'trial',side_effect=[success,success|change]):
                self.assertFalse(bench.run(True)['ok'])

    def test_temporary_socket_isolated_from_household(self):
        class StandIn:
            def __init__(self, db, controller):
                seen.append(db)
                self.controller = controller
            def __enter__(self):
                return self
            def __exit__(self,*_):
                pass
            def run(self, done):
                done.wait()
        seen = []
        with tempfile.TemporaryDirectory() as raw, patch.dict(os.environ, MALTESE_HOME=raw), \
                patch.object(bench.ipc, 'Service', StandIn), \
                patch.object(bench.ipc, 'call', return_value={'mode':'simulation'}) as client:
            frames = plan(calibration(),'nod')[:4]
            result = bench.trial('nod',frames,True)
            self.assertEqual(result['ack_frames'],len(frames))
            self.assertNotIn('ticket',json.dumps(result))
            self.assertEqual(list(Path(raw).iterdir()), [])
            self.assertFalse(seen[0].parent.exists())
            for call in client.call_args_list:
                self.assertEqual(call.args[0], seen[0])
                self.assertIn(call.args[1], {'motion','status','senses'})


if __name__ == '__main__':
    unittest.main()
