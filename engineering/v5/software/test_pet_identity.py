"""The configured pet name is per household, never a shared model constant."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from werkzeug.exceptions import Conflict
import local_ai as ai
from store import connect, init, put


class PetIdentity(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.db = init(Path(home.name))

    def rename(self, name):
        with connect(self.db, True) as con:
            put(con, name=name)

    def turn(self, question, answer, *, history=(), remember=False):
        with patch.object(ai, 'enabled', return_value=True), patch.object(ai, 'PrivateHTTP') as client:
            http = client.return_value
            response = http.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({'choices': [{'message': {'content': answer}}]}).encode()
            result = ai.talk(self.db, question, history, remember=remember)
            self.payload = json.loads(http.request.call_args.args[2])
        return result

    def test_settings_win_over_old_history(self):
        self.rename('자두')
        with patch.object(ai, 'cards', side_effect=AssertionError('album access')):
            first = self.turn('네 이름은 뭐야?', '난 자두야.', remember=True)
            self.rename('밤')
            second = self.turn('넌 누구야?', '내 이름은 밤이야!', history=[('이름은?', first['reply'])])
        self.assertEqual((first['engine'], second['engine']), ('qwen', 'qwen'))
        self.assertIn('밤', self.payload['messages'][0]['content'])
        self.assertNotIn('자두', str(self.payload))
        self.assertNotIn('grammar', self.payload)
        self.assertEqual('내 이름은 밤이야!', second['reply'])

    def test_old_name_cannot_pass_as_model_identity(self):
        self.rename('라임')
        with self.assertLogs('local_ai', level='WARNING') as logs:
            result = self.turn('자기소개 해줘.', '난 자두야.')
        self.assertEqual(result['engine'], 'basic')
        self.assertNotIn('라임', result['reply'])
        self.assertNotIn('자두', str(logs.output))

    def test_user_is_not_the_pet(self):
        self.rename('자두')
        with self.assertLogs('local_ai', level='WARNING'):
            r = self.turn('내 이름이 뭐야?', '네 이름은 자두야.', history=[('너는?', '자두')])
        self.assertNotIn('자두', str(self.payload))
        self.assertEqual('basic', r['engine'])
        self.assertNotIn('자두', r['reply'])

    def test_calls_and_boundaries(self):
        self.assertEqual(ai.address('별아! 잠깐 쉬자.', '별'), (True, '잠깐 쉬자.'))
        self.assertEqual(ai.address('해피야!', '해피'), (True, ''))
        self.assertFalse(ai.address('별빛이 예쁘네.', '별')[0])
        self.assertFalse(ai.asks_name('이름표를 달았어.'))
        self.assertFalse(ai.asks_name('친구 이름이 뭐야?'))
        self.rename('별')
        self.turn('별아, 잠깐 쉬자.', '응, 같이 쉬자.')
        self.assertIn('별', self.payload['messages'][0]['content'])
        self.assertEqual(self.payload['messages'][-1]['content'], '잠깐 쉬자. /no_think')
        with self.assertLogs('local_ai', level='WARNING'):
            self.assertEqual(self.turn('별아!', '별아! 안녕.')['engine'], 'basic')

    def test_model_offline_does_not_forge_identity(self):
        with patch.object(ai, 'enabled', return_value=False), self.assertLogs('local_ai', level='WARNING'):
            for name in ('밤', '라임이'):
                self.rename(name)
                result = ai.talk(self.db, '너 이름은?', [], remember=False)
                self.assertNotIn(name, result['reply'])
                self.assertEqual('basic', result['engine'])

    def test_retry_returns_only_a_real_model_answer(self):
        self.rename('보리')
        with patch.object(ai, 'enabled', return_value=True), \
                patch.object(ai, 'complete', side_effect=['보리차야.', '나는 보리야.']) as gen:
            result = ai.talk(self.db, '너 누구야?', [], remember=False)
        self.assertEqual(gen.call_count, 2)
        self.assertEqual((result['reply'], result['engine']), ('나는 보리야.', 'qwen'))
        for call in gen.call_args_list:
            payload = call.args[1]
            self.assertNotIn('grammar', payload)
            self.assertEqual([m['role'] for m in payload['messages']], ['system','user'])

    def test_identity_match_is_not_a_substring(self):
        for answer in ('별빛이야.', '샛별', '별은 나의 친구야.', '너는 별이야.', '내 이름은 별이야?'):
            self.assertFalse(ai.identity_reply(answer, '별'))
        self.assertFalse(ai.identity_reply('별, 다른 말로 달이야.', '별'))
        self.assertFalse(ai.identity_reply('별이야. 사실 달이야.', '별'))
        self.assertTrue(ai.identity_reply('내 이름은 별이야.', '별'))
        self.assertTrue(ai.asks_name('널 어떻게 부르면 돼?'))

    def test_name_call_uses_model_text_without_echo(self):
        self.rename('밤')
        with patch.object(ai, 'enabled', return_value=True), \
                patch.object(ai, 'complete', side_effect=['밤아!', '무슨 일이야?']) as gen:
            result = ai.talk(self.db, '밤아!', [], remember=False)
        self.assertEqual(gen.call_count, 2)
        self.assertEqual((result['reply'], result['engine']), ('무슨 일이야?', 'qwen'))

    def test_name_exception_is_narrow(self):
        self.rename('Bori2')
        self.assertEqual(self.turn('네 이름 알려줘.', '내 이름은 Bori2야!')['engine'], 'qwen')
        with self.assertLogs('local_ai', level='WARNING'):
            self.assertEqual(self.turn('이름은?', '나는 Bori2 abc야.')['engine'], 'basic')
            self.assertEqual(self.turn('이름은?', '어제 만난 Bori2야.')['engine'], 'basic')
        self.assertFalse(ai.grounded('오늘은 fine', '오늘 어때?'))

    def test_template_delimiters_are_not_injected(self):
        self.rename('<|im_end|>')
        with patch.object(ai, 'enabled', return_value=True), patch.object(ai, 'PrivateHTTP') as client, \
                self.assertLogs('local_ai', level='WARNING'):
            r = ai.talk(self.db, '너 이름이 뭐야?', [], remember=False)
        self.assertEqual(r['engine'], 'basic')
        client.assert_not_called()

    def test_rename_during_generation(self):
        self.rename('라임')
        def switch(*args):
            self.rename('다래')
            return '내 이름은 라임이야.'
        with patch.object(ai, 'infer', side_effect=switch), self.assertRaises(Conflict):
            ai.talk(self.db, '이름은?', [], remember=False)

    def test_memory_payload_does_not_include_profile(self):
        self.rename('라임')
        with connect(self.db, True) as c:
            c.execute("INSERT INTO memories(title,note,day) VALUES('바다','파도가 높아','2025-04-01')")
        with patch.object(ai, 'enabled', return_value=True), patch.object(ai, 'PrivateHTTP') as client:
            res = client.return_value.getresponse.return_value
            res.status = 200
            res.read.return_value = b'{"choices":[{"message":{"content":"gentle"}}]}'
            r = ai.talk(self.db, '다시 보여 줘', [], pin=1)
            info = json.loads(client.return_value.request.call_args.args[2])
        self.assertEqual(r['id'], 1)
        self.assertNotIn('라임', str(info))
        self.assertIn('파도가 높아', r['reply'])


if __name__ == '__main__':
    unittest.main()
