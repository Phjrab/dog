"""Calendar, R3 archive migration, marks and automatic greetings, offline."""
import tempfile
import unittest
from datetime import date, datetime
from unittest.mock import patch

from keepsakes import occasions
from routines import save
from server import DEFAULT_ORIGIN, create_app
from store import cards, connect, get, init, issue_pairing, presence


class CalendarTest(unittest.TestCase):
    def test_today_year_rollover_and_future_start(self):
        items = [dict(id=i, day=d, anniversary=True) for i, d in enumerate((
            '2020-01-01', '2024-12-30', '2026-12-31', '2029-12-31', 'bad-date'))]
        items.append(dict(id=5, day='2021-12-31', anniversary=False))
        self.assertEqual(occasions(items, date(2026, 12, 31)), [
            dict(id=2, date='2026-12-31', days=0, years=0),
            dict(id=0, date='2027-01-01', days=1, years=7),
            dict(id=1, date='2027-12-30', days=364, years=3),
            dict(id=3, date='2029-12-31', days=1096, years=0),
        ])

    def test_february_29_returns_to_leap_day(self):
        items = [dict(id=1, day='2024-02-29', anniversary=True)]
        self.assertEqual(occasions(items, date(2025, 2, 28)),
                         [dict(id=1, date='2025-02-28', days=0, years=1)])
        self.assertEqual(occasions(items, date(2028, 2, 28)),
                         [dict(id=1, date='2028-02-29', days=1, years=4)])
        self.assertEqual(occasions(items, date(2028, 3, 1))[0]['date'], '2029-02-28')


class MarksTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = init(folder.name)
        with connect(self.path, True) as db:
            # Reproduce an R3 database with unmarked memories on disk.
            db.execute('DROP TABLE memory_marks')
            db.executemany('INSERT INTO memories(title,day,note) VALUES(?,?,?)', [
                ('여름', '2022-08-01', '바다'), ('겨울', '2023-12-31', '눈'),
                ('봄', '2024-05-01', '공원'), ('가을', '2025-10-10', '소풍')])
            code = issue_pairing(db)
        self.app = create_app(folder.name, DEFAULT_ORIGIN)
        self.client = self.app.test_client()
        self.options = dict(base_url=DEFAULT_ORIGIN,
                            headers={'Origin': DEFAULT_ORIGIN, 'X-Maltese-UI': '1'})
        login = self.client.post('/api/login', json={'code': code}, **self.options)
        self.assertEqual(login.status_code, 200)

    def mark(self, number, changes, expected=200):
        r = self.client.post(f'/api/memories/{number}/marks', json=changes, **self.options)
        self.assertEqual(r.status_code, expected)
        if expected == 200:
            self.assertEqual(r.json, {'ok': True})

    def test_archive_upgrade_partial_update_restart_edit_and_delete(self):
        with connect(self.path) as db:
            self.assertTrue(all(m['favorite'] is False and m['anniversary'] is False
                                for m in cards(db)))
        self.mark(1, {'favorite': True})
        self.mark(1, {'anniversary': True})
        self.mark(1, {'anniversary': True})
        state = self.client.get('/api/state', **self.options).json
        today = date.fromisoformat(state['routines']['today'])
        self.assertEqual(state['occasions'], occasions(state['memories'], today))
        self.assertEqual([m['id'] for m in state['occasions']], [1])
        with connect(init(self.path.parent)) as db:
            item = cards(db)[-1]
            self.assertEqual(item['note'], '바다')
            self.assertIs(item['favorite'], True)
            self.assertIs(item['anniversary'], True)
        self.mark(1, {'favorite': False})
        edit = dict(title='산책', day='2024-01-03', note='거리')
        self.assertEqual(self.client.post('/api/memories/1/edit', json=edit,
                                          **self.options).status_code, 200)
        with connect(self.path) as db:
            items = cards(db)
            self.assertFalse(any(m['favorite'] for m in items))
            self.assertEqual(occasions(items, date(2026, 1, 1)),
                             [dict(id=1, date='2026-01-03', days=2, years=2)])
        self.assertEqual(self.client.delete('/api/memories/1', **self.options).status_code, 200)
        with connect(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM memory_marks').fetchone()[0], 0)
        self.mark(1, {'favorite': True}, 404)

    def test_authentication_origin_strict_booleans_and_bounds(self):
        url = '/api/memories/1/marks'
        valid = {'favorite': True}
        self.assertEqual(self.app.test_client().post(url, json=valid,
                                                     **self.options).status_code, 401)
        self.assertEqual(self.client.post(url, json=valid, base_url=DEFAULT_ORIGIN).status_code, 403)
        for body in ({}, [], True, {'favorite': 'true'}, {'favorite': 1},
                     {'anniversary': None}, {'favorite': False, 'id': 2}):
            with self.subTest(body=body):
                self.mark(1, body, 400)
        self.mark(2**63, valid, 404)
        with connect(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM memory_marks').fetchone()[0], 0)

    def test_arrival_priorities_rotation_and_duplicate_events(self):
        self.mark(1, {'favorite': True})
        self.mark(2, {'anniversary': True})
        self.mark(3, {'anniversary': True, 'favorite': True})
        now = int(datetime(2026, 12, 31, 12).timestamp())
        with connect(self.path, True) as db:
            self.assertTrue(presence(db, 'home', 'phone', now))
            self.assertEqual(get(db, 'highlight'), '2')
            self.assertIn('3년', get(db, 'message'))
            for index, expected in enumerate(('3', '1', '3'), 1):
                stamp = now + index * 86400
                self.assertTrue(presence(db, 'away', 'phone', stamp - 1))
                self.assertTrue(presence(db, 'home', 'ble', stamp))
                self.assertFalse(presence(db, 'home', 'phone', stamp + 1))
                self.assertEqual(get(db, 'highlight'), expected)

    def test_manual_and_quiet_arrivals_do_not_read_the_album(self):
        self.mark(2, {'anniversary': True, 'favorite': True})
        now = int(datetime(2026, 12, 31, 12).timestamp())
        with connect(self.path, True) as db, patch('store.cards') as read:
            save(db, {'manual_only': True})
            presence(db, 'home', 'phone', now)
            self.assertEqual(get(db, 'highlight'), '0')
            self.assertGreater(int(get(db, 'arrival_ns')), 0)
            presence(db, 'away', 'phone', now + 1)
            save(db, {'manual_only': False, 'quiet_now': True})
            presence(db, 'home', 'ble', now + 2)
            self.assertEqual(get(db, 'highlight'), '0')
            self.assertEqual(get(db, 'arrival_ns'), '0')
            read.assert_not_called()

    def test_future_favorite_is_not_a_past_event(self):
        self.mark(3, {'favorite': True, 'anniversary': True})
        now = int(datetime(2023, 5, 1, 12).timestamp())
        with connect(self.path, True) as db:
            self.assertTrue(presence(db, 'home', 'dashboard', now))
            self.assertEqual(get(db, 'highlight'), '1')


if __name__ == '__main__':
    unittest.main()
