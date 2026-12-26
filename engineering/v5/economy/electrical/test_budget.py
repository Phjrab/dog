"""E1 offline unit tests. Synthetic loads only. No motor commands."""
import csv
import subprocess
import sys
import tempfile
import unittest

from budget import ROOT, PROFILES, estimate, check_pwm


class Electrical(unittest.TestCase):
    def test_supply_and_signal(self):
        check_pwm(ROOT/'pwm.csv')
        original = (ROOT/'pwm.csv').read_text(encoding='utf-8')
        for old, new in [('PWM0', 'PWM3'), ('SERVO_5V', 'SW12'), ('SYS_GND', 'open'),
                         ('E1-HP', 'H12'), ('5,50', '3.3,50'), ('no', 'yes')]:
            with self.subTest(new=new), tempfile.NamedTemporaryFile('w', dir=ROOT) as file:
                file.write(original.replace(old, new, 1))
                file.flush()
                with self.assertRaises(ValueError):
                    check_pwm(file.name)

    def test_price_snapshot(self):
        with (ROOT/'stock.csv').open(encoding='utf-8') as f:
            row, = csv.DictReader(f)
        self.assertEqual(row['goods_seq'], '15819780')
        self.assertEqual(int(row['qty']), 4)
        self.assertGreaterEqual(int(row['stock_search']), 4)
        self.assertEqual(int(row['unit_krw_before_vat']) * 11,
                         int(row['unit_krw_vat_included']) * 10)
        self.assertEqual(int(row['unit_krw_vat_included']) * 4,
                         int(row['subtotal_krw_vat_included']))

    def test_source_voltage_intersection(self):
        with (ROOT/'specifications.csv').open(encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(max(float(r['voltage_min_v']) for r in rows), 5)
        self.assertEqual(min(float(r['voltage_max_v']) for r in rows), 6)
        self.assertTrue(all(r['stall_current_a'] == 'unknown' for r in rows))

    def test_nominal(self):
        row = estimate(*PROFILES['interaction'])
        self.assertAlmostEqual(row['servo_W'], 7.5)
        self.assertAlmostEqual(row['pack_W'], (20+9.5/.9)/.96)
        self.assertAlmostEqual(row['estimated_h']*row['pack_W'], 48.96*.8)
        self.assertAlmostEqual(row['servo_sum_at_4A'], 4.2944)
        self.assertAlmostEqual(row['servo_sum_at_5A'], 6.368)

    def test_charging_is_external_only(self):
        load = PROFILES['greeting_peak']
        on, off = estimate(*load), estimate(*load, charge_a=0)
        self.assertEqual(on['pack_W'], off['pack_W'])
        self.assertAlmostEqual(on['adapter_A'] - off['adapter_A'], 16.8*1.5/.88/19)
        self.assertEqual(on['estimated_h'], '')

    def test_pack_thresholds_and_converter(self):
        rows = [estimate(20, .4, [a]*4) for a in (1, 1.5, 2, 2.5, 3)]
        self.assertEqual([r['screen'] for r in rows[:3]], ['within_target','over_4A_target','over_5A'])
        self.assertEqual(rows[3]['rail_screen'], 'at_or_over_10A_IC')
        self.assertLess(rows[2]['nominal_A'], 5)
        self.assertGreater(rows[2]['check_A'], 5)
        stressed = estimate(20, .4, [2]*4, True, rail_v=5.25)
        self.assertGreater(stressed['check_A'], rows[2]['check_A'])
        self.assertEqual(stressed['estimated_h'], '')

    def test_non_finite_or_unsupported(self):
        for kwargs in [dict(pack_v=0),dict(rail_v=4.8),dict(rail_v=6.6),
                       dict(usable=1.1),dict(charge_a=-1),dict(charge_a=float('nan'))]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                estimate(*PROFILES['idle'], **kwargs)
        for current in ([0.1]*3, [float('inf')]*4, [-1]*4):
            with self.assertRaises(ValueError):
                estimate(20, .4, current)

    def test_reproduce_exports(self):
        for name, args in [('budget.csv', []), ('sensitivity.csv', ['--sensitivity'])]:
            output = subprocess.check_output([sys.executable, '-B', str(ROOT/'budget.py'), *args])
            self.assertEqual(output, (ROOT/name).read_bytes())


if __name__ == '__main__':
    unittest.main()
