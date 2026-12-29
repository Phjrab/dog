"""Korean companion replies. No model, device or user database is required."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import local_ai as ai


class KoreanReplies(unittest.TestCase):
    def reply(self, text, prompt='잠깐 쉬자.', history=()):
        with patch.object(ai, 'enabled', return_value=True), patch.object(ai, 'PrivateHTTP') as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({'choices': [{'message': {'content': text}}]}).encode()
            result = ai.talk(Path('unused.db'), prompt, history, remember=False)
            self.payload = json.loads(client.return_value.request.call_args.args[2])
            return result

    def test_trailing_paw_preserves_generated_text(self):
        for raw in ('같이 쉬자! 🐾', '같이 쉬자!🐾️', '같이 쉬자! 🐾 🐾', '같이 쉬자!😊'):
            with self.subTest(raw=raw):
                r = self.reply(raw)
                self.assertEqual((r['engine'], r['reply']), ('qwen', '같이 쉬자!'))

    def test_filter_still_checks_every_sentence(self):
        for raw, reason in [('🐾', 'missing_korean'), ('좋아🐾 같이 쉬자.', 'character'),
                            ('같이 쉬자! abc 🐾', 'character'), ('잘 자! 🐶', 'character'),
                            ('어제 같이 쉬었지. 🐾', 'time_or_number'),
                            ('좋아! 5시에 만나자. 🐾', 'time_or_number'),
                            ('기억나. 🐾', 'unsupported_claim'), ('가'*106+'🐾', 'length')]:
            with self.subTest(raw=raw), self.assertLogs('local_ai', level='WARNING') as records:
                r = self.reply(raw)
                self.assertEqual(r['engine'], 'basic')
                self.assertIn('output_filter.'+reason, records.output[0])
                self.assertNotIn(raw, records.output[0])

    def test_transport_is_distinct_and_private(self):
        with patch.object(ai, 'infer', side_effect=OSError('비공개 응답')), \
                self.assertLogs('local_ai', level='WARNING') as records:
            r = ai.talk(Path('unused.db'), '나랑 같이 쉬자.', [], remember=False)
        self.assertIn('transport', records.output[0])
        self.assertNotIn('비공개', records.output[0])
        self.assertNotIn('쉬자', records.output[0])
        self.assertEqual(r['engine'], 'basic')
        self.assertIn('같이 쉬자', r['reply'])

    def test_labels_never_include_exception_text(self):
        for e, label in [(ValueError('unavailable'), 'http_status'),
                         (ValueError('no final answer'), 'incomplete'),
                         (ValueError('invalid label'), 'memory_label'),
                         (KeyError('개인 정보'), 'invalid_response'),
                         (ValueError('unsuitable:개인 정보'), 'invalid_response')]:
            self.assertEqual(ai.fallback_reason(e), label)

    def test_irrelevant_examples_do_not_leak(self):
        for prompt in ('아쉬워.', '내일 일정이 궁금해.', '일을 마쳤는데 속상해.', '기분이 좋아.'):
            self.assertIs(ai.conversation_examples(prompt), ai.EXAMPLES)
        self.assertNotIn(ai.EXAMPLES[-1], ai.conversation_examples('반가워!'))
        self.assertIn('쉬자', ai.simple('잠깐 쉬자.'))

    def test_history_and_last_message_preserved(self):
        self.reply('응, 옆에 있을게.', '조용히 있어 줘.', [('속상해.', '무슨 일이야?')])
        self.assertEqual([m['content'] for m in self.payload['messages'][-3:]],
                         ['속상해.', '무슨 일이야?', '조용히 있어 줘. /no_think'])
        self.assertFalse(self.payload['chat_template_kwargs']['enable_thinking'])

    def test_silent_company_when_offline(self):
        self.assertNotIn('?', ai.simple('아무 말 없이 있어 줘.'))
        self.assertTrue(ai.grounded('오늘은 좀 어때?', '오늘 피곤해.'))
        self.assertFalse(ai.grounded('내일 쉬자.', '오늘 피곤해.'))


if __name__ == '__main__':
    unittest.main()
