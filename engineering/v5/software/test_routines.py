"""R4 household policy boundaries, no actual devices required."""
from datetime import datetime
import tempfile
import unittest
from unittest.mock import patch

from routines import is_quiet, snapshot
from server import create_app, DEFAULT_ORIGIN
from store import init, connect, issue_pairing, get


class Routines(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = init(folder.name)
        self.app = create_app(folder.name, DEFAULT_ORIGIN)
        self.client = self.app.test_client()
        self.options = dict(base_url=DEFAULT_ORIGIN, headers={
            'Origin': DEFAULT_ORIGIN, 'X-Maltese-UI': '1'})
        with connect(self.path, True) as db:
            code = issue_pairing(db)
        self.post('login', code=code)

    def post(self, name, status=200, **kw):
        response = self.client.post('/api/'+name, json=kw, **self.options)
        self.assertEqual(response.status_code, status, response.data)
        return response.json

    def add(self, status=201, **extra):
        fields = dict(day='2021-07-03', title='제주 해변', note='모래를 처음 밟았어')
        response = self.client.post('/api/memories', data=fields | extra, **self.options)
        self.assertEqual(response.status_code, status)
        return response.json.get('id')

    def state(self):
        return self.client.get('/api/state', **self.options).json

    def test_controls_are_authenticated_and_changes_atomic(self):
        changes = {'manual_only': True}
        url = '/api/routines'
        self.assertEqual(self.app.test_client().post(url, json=changes, **self.options).status_code, 401)
        self.assertEqual(self.client.post(url, json=changes, base_url=DEFAULT_ORIGIN).status_code, 403)
        for bad in ({}, {'quiet_start':'07:00'}, {'quiet_end':'24:00'}, {'quiet_start':'9:30'},
                    {'quiet_start': None}, {'manual_only':1}, {'quiet_now':'0'}, {'zone':'Asia/Seoul'}):
            self.post('routines', 400, **bad)
        self.post('routines', 400, manual_only=True, quiet_start='22:10', quiet_end='22:10')
        self.assertFalse(self.state()['routines']['manual_only'])
        self.assertFalse(self.state()['routines']['quiet'])

    def test_clock_boundaries_and_persistence(self):
        self.post('routines', quiet_enabled=True)
        def check(hour, minute, expected):
            moment = datetime(2026,1,1,hour,minute)
            with connect(init(self.path.parent)) as db:
                self.assertIs(is_quiet(db, moment.timestamp()), expected)
                self.assertIs(snapshot(db,moment)['quiet'], expected)
        check(21,59,False)
        check(22,0,True)
        check(6,59,True)
        check(7,0,False)
        self.post('routines',quiet_start='13:30',quiet_end='14:00')
        check(13,29,False)
        check(13,30,True)
        check(14,0,False)
        self.post('routines',quiet_now=True)
        check(15,1,True)
        self.post('presence',state='home')
        with connect(self.path) as db:
            self.assertEqual(get(db,'arrival_ns'),'0')
        self.post('routines',quiet_now=False)
        check(13,45,True)

    def test_album_and_shortcut(self):
        self.add(400, anniversary='1',day='')
        self.add(400, favorite='true')
        n = self.add(anniversary='1',favorite='1',note='')
        state = self.state()
        self.assertEqual(state['occasions'][0]['id'],n)
        self.assertTrue(state['memories'][0]['favorite'])
        self.assertTrue(state['memories'][0]['anniversary'])
        self.assertEqual(self.post('talk',text='언제였어?',pin=n)['id'],n)

    def test_manual_blocks_all_automatic_paths_until_disabled(self):
        n = self.add(favorite='1')
        self.post('presence',state='home')
        self.assertIn('모래',self.state()['message'])
        self.post('routines', manual_only=True)
        self.assertEqual(self.state()['message'],'')
        self.post('presence',state='away')
        self.post('presence',state='home')
        self.assertNotIn('모래',self.state()['message'])
        with patch('local_ai.cards',side_effect=AssertionError('automatic memory read')):
            for prompt in ['그날은 언제였지?', '제주 해변 기억나?', '어제는 피곤했어']:
                self.assertEqual(self.post('talk',text=prompt,recent=n)['id'],0)
        self.assertEqual(self.post('recall',query='제주')['id'],0)
        self.assertEqual(self.post('recall')['id'],0)
        self.assertEqual(self.post('recall',id=n)['id'],n)
        self.assertEqual(self.post('talk',text='언제였지?',pin=n)['id'],n)
        self.assertEqual(self.state()['highlight'],'0')
        self.assertEqual(self.post('talk',text='언제였지?',pin=n,remember=False)['id'],0)
        self.post('routines', manual_only=False)
        self.assertEqual(self.post('talk',text='제주 해변 기억나?')['id'],n)

    def test_grounded_calendar_and_favorites_in_chat(self):
        today=datetime.now().date()
        n=self.add(day=today.isoformat(),anniversary='1',favorite='1')
        m=self.add(title='두 번째 소풍',day=str(today.replace(year=today.year+1,day=1)),anniversary='1')
        with patch('local_ai.infer',side_effect=AssertionError('calendar went to model')):
            for prompt in ('오늘은 무슨 날이야?', '오늘 기념일 있어?', '좋아하는 추억 하나 보여줘'):
                answer=self.post('talk', text=prompt)
                self.assertEqual(answer['id'],n)
                self.assertIn('제주 해변',answer['reply'])
            self.assertEqual(self.post('talk',text='다음 기념일은 언제야?')['id'],m)
            self.post('routines',manual_only=True)
            self.assertEqual(self.post('talk',text='오늘 무슨 날이야?',recent=n)['id'],0)
            self.assertEqual(self.post('talk',text='기념일 언제야?',pin=n)['id'],n)
            self.assertEqual(self.post('talk',text='다음 기념일은 언제야?',pin=n)['id'],n)

    def test_setting_changed_during_inference(self):
        self.add()
        def toggle(*args):
            self.post('routines',manual_only=True)
            return 'private'
        with patch('local_ai.infer',side_effect=toggle):
            self.post('talk',409,text='제주 해변 기억나?')
