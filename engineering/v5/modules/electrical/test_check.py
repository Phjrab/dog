"""Electrical contract tests with synthetic records only."""
import csv
import tempfile
import unittest
from pathlib import Path

import check


class Contract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=check.HERE)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ids = check.plan()
        self.rows = []
        for key, rule in check.checklist('all', self.ids):
            value = str(sum(rule) / 2) if isinstance(rule, tuple) else rule
            self.rows.append([key, value])

    def write(self, header, rows):
        f = self.root/'copy.csv'
        with f.open('w', encoding='utf-8', newline='') as dest:
            out = csv.writer(dest)
            out.writerow(header)
            out.writerows(rows)
        return f

    def copy(self, name, changes, scope=None):
        with (check.HERE/name).open(encoding='utf-8', newline='') as f:
            header, *rows = csv.reader(f)
        for row in rows:
            for key, val in changes.get(row[0], {}).items():
                row[header.index(key)] = val
        return self.write(header, [r for r in rows if not scope or r[0] in scope])

    def inspect(self, rows):
        check.inspect('all', self.ids, self.write(['step', 'value'], rows))

    def test_standard_and_standalone(self):
        self.assertEqual(self.ids, dict(pitch='1', roll='2', yaw='4', tail='6'))
        for module, roles in [('H1', {'pitch', 'roll'}), ('C1', {'yaw'}), ('T1', {'tail'})]:
            self.assertEqual(set(check.plan(module)), roles)
            p = self.copy('connections.csv', {}, check.MODULES[module])
            self.assertEqual(set(check.plan(module, ports=p)), roles)
        self.assertIn('tail_min_V', dict(check.checklist('C1', check.plan('C1'))))

    def test_wrong_rail_key_pin_or_ground(self):
        for link, key, val in [
                ('head', 'nominal_v', '5'), ('tail', 'power', 'SW12'), ('tail', 'key', 'H12'),
                ('yaw', 'signal', 'DXL_H'), ('head', 'return', ''), ('eye', 'power', 'SW5'),
                ('control', 'power', 'AUX_PRE_CUT'), ('tail', 'logic_v', '12'),
                ('head', 'termination', '1:VDD|2:GND|3:DATA'), ('jetson', 'source', 'C1.RRC2054')]:
            with self.subTest(link=link, key=key), self.assertRaises(ValueError):
                check.plan(ports=self.copy('connections.csv', {link: {key: val}}))

    def test_duplicate_or_missing(self):
        p = self.copy('connections.csv', {}, {'head'})
        with self.assertRaises(ValueError):
            check.plan('H1', ports=p)
        with p.open('a') as out:
            out.write(p.read_text().splitlines()[-1]+'\n')
        with self.assertRaisesRegex(ValueError, '중복'):
            check.plan('H1', ports=p)

    def test_mirrored_head_mapping(self):
        p = self.copy('axes.csv', {'pitch': {'dxl_id': '2'}, 'roll': {'dxl_id': '1'}})
        ids = check.plan(axes=p)
        self.assertEqual((ids['pitch'], ids['roll']), ('2', '1'))
        with self.assertRaisesRegex(ValueError, 'pitch_dxl_id'):
            check.inspect('all', ids, self.write(['step', 'value'], self.rows))

    def test_wrong_motor_settings(self):
        for role, key, val in [('pitch','dxl_id','2'), ('pitch','dxl_id','254'), ('tail','dxl_id','4'),
                               ('yaw','dxl_id','1'), ('pitch','logical_no','1'), ('roll','link','yaw'),
                               ('yaw','baud','9600'), ('tail','protocol','1.0'), ('yaw','model_no','1160')]:
            with self.subTest(role=role, key=key), self.assertRaises(ValueError):
                check.plan(axes=self.copy('axes.csv', {role: {key: val}}))

    def test_synthetic_record(self):
        self.inspect(self.rows)

    def test_skipped_or_reordered_steps(self):
        for rows in [self.rows[1:], [self.rows[1], self.rows[0], *self.rows[2:]]]:
            with self.assertRaises(ValueError):
                self.inspect(rows)

    def test_bad_measurement_or_identity(self):
        for field, val in [('head_min_V','NaN'), ('tail_max_V','12'), ('yaw_min_V','-5'),
                           ('head_min_V','12.5'), ('eye_max_V','inf'), ('jetson_max_V','20.5'),
                           ('eye_min_V',''), ('tail_model','1160'), ('pitch_dxl_id','2'),
                           ('key_pinout_common_ground_no_shorts',''), ('uvc_no_disconnect','NO')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.inspect([[k, val if field == k else v] for k, v in self.rows])


if __name__ == '__main__':
    unittest.main()
