import unittest
from copy import deepcopy
from datetime import date

from memory_match import match


def card(key, day, title, note=''):
    return dict(id=key, day=day, title=title, note=note, photo=False, duration=0)


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.items = [
            card(5, '2025-12-25', '첫눈', '하얀 눈 위에서 발자국을 남겼어'),
            card(4, '2025-07-03', '제주 바다', '모래사장에서 빨간 공과 함께'),
            card(3, '2024-05-05', '한강 산책', '엄마랑 벚꽃을 봤지'),
            card(2, '2024-04-08', '두 번째 생일', '케이크와 샛노란 풍선'),
            card(1, '2023-08-15', '부산 해변', '모래사장과 파란 공'),
        ]

    def choose(self, text, expected, *, asking=None, items=None, **options):
        items = self.items if items is None else items
        result = match(items, text, **options)
        self.assertEqual(set(result), {'item', 'asking', 'reason'})
        self.assertTrue(result['reason'])
        self.assertIsInstance(result['asking'], bool)
        if asking is not None:
            self.assertIs(result['asking'], asking, text)
        want = next((m for m in items if m['id']==expected), None)
        self.assertIs(result['item'], want, (text, result))

    def test_topics(self):
        for prompt, expected in [
            ('우리 한강에서 같이 산책했던 날 기억나?',3),
            ('한 강에서 걷던 날 사진 보여줘',3),
            ('한강산책',3),('그때 한강산책 영상 보여줘',3),
            ('엄마랑 벚꽃 구경 기억나?',3),
            ('제주도 바닷가에 갔던 날을 기억해?',4),
            ('부산 해수욕장에 갔던 사진',1),
            ('케익이랑 샛노란 풍선 기억나?',2),
            ('첫 눈 오던 날 기억나?',5),
            ('빨간 공이랑 놀던 날 기억나?',4),
            ('2025-07-03',4),('2025.7.3 사진 보여줘',4),
            ('2024년 5월 5일에 찍은 사진',3),('4월 8일 추억',2),
            ('2024년 봄 산책 기억나?',3),('2023년 여름 바다 이야기',1),
            ('겨울 사진 보여줘',5),('2024년 추억 알려줘',3),
            ('첫 추억 들려줘',1),('최근 추억 보여줘',5),
        ]:
            with self.subTest(prompt=prompt):self.choose(prompt,expected)

    def test_no_related_record(self):
        for prompt in ('광주에서 산책하던 거 기억나?', '한강 바닷가 사진 보여줘',
                       '2024년 겨울 추억 있어?', '2025년 4월에 한강 산책 사진',
                       '제주도 생일 기억나?', '2024-02-30 추억', '달나라 사진 보여줘'):
            with self.subTest(prompt=prompt):self.choose(prompt,None,asking=True,recent=3)
        self.choose('부산 기억나?',None,items=[],asking=True)

    def test_chitchat(self):
        for text in ('오늘 피곤해','배고파','오늘 공원에 갔다 왔어','내일 한강 산책 가자',
                     '산책 가자', '나 제주도 가고 싶어', '사진 찍자','응','잘 자','지금 뭐해?',
                     '기억력이 안 좋아','기억해 줘','안녕','', '오늘', '사진 찍는 법', '고마워'):
            with self.subTest(text=text):self.choose(text,None,asking=False,recent=3)

    def test_context(self):
        self.choose('제주도 사진 보여줘',2,pin=2,recent=4)
        self.choose('한강 산책',None,pin=999,recent=3,asking=True)
        for text in ('그날은?', '그때는 어땠어?', '그 사진은?', '그날 뭐 했지?', '더 알려줘', '언제였어?'):
            with self.subTest(text=text):self.choose(text,3,recent=3,asking=True)
        self.choose('그날은?',None,asking=True)
        self.choose('그날은?',None,recent=99,asking=True)
        self.choose('그날 부산은?',1,recent=3)
        self.choose('그날 대구는?',None,recent=3,asking=True)

    def test_recall_question_keeps_the_subject(self):
        cards = [
            card(21, '2025-12-02', '부산 첫날', '모래사장에서 놀았어.'),
            card(20, '2025-11-02', '제주 첫날', '솜이가 처음으로 눈밭을 뛰었어.'),
        ]
        for prompt in ('제주도에서 뭘 했더라?', '제주 첫날 다시 보고 싶어',
                       '제주도에서뭐했더라?', '제주도에서 무슨 일이 있었지?',
                       '제주 첫날 다시보고싶어', '제주도 첫날 사진 다시 보여줘'):
            with self.subTest(prompt=prompt):
                self.choose(prompt,20,items=cards,recent=21,asking=True)
        for prompt in ('제주 둘째날 다시 보고 싶어', '서울 첫날 다시 보고 싶어',
                       '제주도에서 모래사장 사진 다시 보여줘', '제주에서 뭘 먹었더라?'):
            with self.subTest(prompt=prompt):
                self.choose(prompt,None,items=cards,recent=21,asking=True)
        self.choose('제주도에서 뭘 할까?',None,items=cards,recent=20,asking=False)
        self.choose('다시 보고 싶어',None,items=cards,recent=20,asking=False)
        self.choose('제주도에서 뭘 했더라?',21,items=cards,pin=21)

    def test_private_and_stable(self):
        before=deepcopy(self.items)
        self.choose('한강 산책',3)
        self.assertEqual(before,self.items)
        self.choose('그때는?',None)
        self.choose('한강 산책',3,items=list(reversed(self.items)))
        year=date.today().year
        self.choose('작년 가을 추억',10,items=[card(10,f'{year-1}-09-01','피크닉')])
        self.choose('봄 사진 보여줘',None,items=[card(22,'','봄')],asking=True)
        self.choose('한강 산책',3,items=self.items+[card(9,'2025-12-25','공원','한강 산책')])

if __name__=='__main__':
    unittest.main()
