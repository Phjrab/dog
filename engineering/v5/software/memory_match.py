"""One local title/note/date match. No media, database, network or session state."""
from datetime import date, timedelta
import re
import unicodedata


def _words(text):
    return ' '.join(re.findall(r'[가-힣a-z0-9]+', unicodedata.normalize('NFKC', str(text or '')).casefold()))


def _compact(text):
    return _words(text).replace(' ', '')


def _result(item, asking, reason):
    return {'item': item, 'asking': bool(asking), 'reason': reason}


def _by_id(items, chosen, reason):
    item = next((i for i in items if i['id'] == chosen), None)
    return _result(item, True, reason if item is not None else '지정한 추억이 없음')


# A reference must account for the whole utterance. In particular a new
# location in "그날 부산에도 갔어?" must not inherit the last card.
_FOLLOW = re.compile(
    r'(?:(?:그날|그때|거기|그곳|그사진|그영상|그동영상|그추억|그이야기|그얘기)'
    r'(?:에|에는|은|는|도|에서|에서는|이|가|의|을|를)?(?:우리|우리둘이)?(?:또|뭐|무엇을|뭘|무슨일이|어디서|누구랑|언제|어디|어떻게|좀|조금|더|같이|자세히|있었|했|뭐했|놀았|찍었|갔|좋았|어땠|이야기|얘기|알려|말해|들려|해|보여|줘|줄래|였지|였어|인가|지|어|니|나|을까|었어|더라|요){0,8}'
    r'|(?:좀|조금|더|조금더|좀더|더자세히|좀더자세히)(?:말해|들려|이야기해|얘기해|알려|보여)(?:줘|줄래|주세요)(?:요)?'
    r'|(?:언제|어디|누구)(?:였지|였어|였더라|랑갔지|였나요|였을까)(?:요)?)')

_CUE = re.compile(
    r'추억|기억(?:나|해|하|이|을|나는|났|에|속|할|남|하고|해줘|하시|나는|$)|회상|'
    r'그때|그날|예전|옛날|옛적|지난번|저번|전에우리|생각나|떠올|떠오르|그리워|'
    r'갔던|놀던|뛰던|걷던|하던|했던|먹던|찍은|찍었던|봤던|갔었|갔지|였지|였더라|'
    r'했었|했지|했더라|었더라|갔을때|했을때|보았을때|봤을때|놀았을때|사진|영상|동영상|'
    r'찾아줘|꺼내|보여줘|들려줘|기록을|앨범')
_NORMAL = re.compile(
    r'내일|모레|다음주|다음달|다음에|계획|예약|추천해|예보|날씨어때|'
    r'(?:가자|갈까|갈래|갈거야|하자|할래|할까|하고싶어|가고싶어|먹고싶어|찍자|찍어줘|배고파|졸려|피곤해|힘들어|안녕|반가워|고마워)(?:요)?$')
_IGNORE = re.compile(
    r'기억력|기억장치|기억상실|기억하지마|기억해둬|기억해놔|기억해줘$|'
    r'잊어줘|꺼내지마|보여주지마|저장해|삭제해|사진찍는법|영상편집|동영상편집|업로드방법')
_ALIASES = (
    ('생일', ('생일날','생일파티','생신','생일잔치','생일축하')),
    ('바다', ('바닷가','바다가','해변가','해변','해수욕장','바닷물','바닷바람')),
    ('산책', ('산책하던','산책했던','산책한','산책할','산책갔던','산책길','산책하러',
             '걸었던','걷던','걸었을','걸으며','걷기','산보')),
    ('여행', ('여행갔던','여행한','여행을떠난','나들이','소풍')),
    ('벚꽃', ('벚나무꽃','벚꽃놀이','벚꽃구경')),
    ('제주', ('제주도',)), ('한강', ('한강변',)), ('첫', ('처음으로','처음')),
    ('입양', ('입양했던','입양한','가족이된','가족이됐던')),
    ('만남', ('만났던','만난','만났을','만나던')),
    ('케이크', ('케익',)), ('캠핑', ('야영',)), ('물놀이', ('물장구',)),
    ('크리스마스', ('성탄절','크리스마스날')), ('강아지', ('댕댕이','멍멍이')),
)


def _concept(text):
    for common, variants in _ALIASES:
        for variant in variants:
            text = text.replace(variant, common)
    return text


_SEASONS = {'봄': {3, 4, 5}, '여름': {6, 7, 8}, '가을': {9, 10, 11}, '겨울': {12, 1, 2}}
_NUMERIC = re.compile(r'(?<!\d)(\d{4})\s*[.\-/]\s*(\d{1,2})(?:\s*[.\-/]\s*(\d{1,2}))?(?!\d)')
_DATE = re.compile(r'(?<!\d)(\d{4})\s*년?|(?<!\d)(\d{1,2})\s*(월|일)(?!상|기|정|본)')
_SEASON = re.compile(r'(봄|여름|가을|겨울)(?=$|\s|에|날|때|여행|산책|사진|영상|추억|기억|휴가|바다|방학|의|은|은요|은데|부터|마다|이었)')
_RELATIVE = {'올해': 0, '금년': 0, '지난해': -1, '작년': -1, '재작년': -2}


def _calendar(prompt):
    text = unicodedata.normalize('NFKC', prompt).casefold()
    text = _NUMERIC.sub(lambda m: f'{m[1]}년 {m[2]}월 ' + (f'{m[3]}일 ' if m[3] else ''), text)
    text = _words(text)
    fields = {}
    for term, delta in reversed(tuple(_RELATIVE.items())):
        if term in text:
            text = text.replace(term, f'{date.today().year+delta}년 ')
    for term, delta in [('그제', 2), ('어제', 1), ('오늘', 0)]:
        if term in text:
            d = date.today() - timedelta(days=delta)
            text = text.replace(term, f'{d.year}년 {d.month}월 {d.day}일 ')

    def capture(m):
        key, value = ('year', int(m[1])) if m[1] else ('month' if m[3]=='월' else 'day', int(m[2]))
        fields[key] = value if fields.get(key, value)==value else -1
        return ' '
    text = _DATE.sub(capture, text)
    seasons = set(_SEASON.findall(text))
    return _SEASON.sub(' ', text), fields, seasons


def _fits(day, fields, seasons):
    if not fields and not seasons:
        return True
    try:
        when = date.fromisoformat(str(day))
    except (TypeError, ValueError):
        return False
    return all(getattr(when,k)==v for k,v in fields.items()) and all(when.month in _SEASONS[s] for s in seasons)


# Drop a whole recall question only at the end, before splitting off particles.
# Keeping the preceding subject prevents a different place or event from matching.
_RECALL_END = re.compile(
    r'(?:(?:뭐|뭘|무엇을)\s*(?:했더라|했었더라|했지|했었지|했어|했었어|했나요)'
    r'|무슨\s*일이?\s*있었(?:더라|지|어|나요)'
    r'|다시\s*(?:보고\s*싶(?:어|다|어요)|보여\s*(?:줘|주세요|줄래)))'
    r'(?:요)?$')


# Strip conversational endings only from the query. Cards remain verbatim.
_PARTICLE = re.compile(
    r'(?:에서부터|으로부터|에서는|에서도|에서의|에서만|에선|에게서|이랑|하고|으로|에서|'
    r'했던|하던|하러|했던날|에다가|까지|이었어|였지|였어|때는|때의|한날|인날|하던날|'
    r'에게|이라도|이라면|이나|에는|랑|한테|만|날|때|이야|은|는|을|를|에|의|와|과|로|도|가|이|좀|요)$')
_FILL = re.compile(
    r'기억(?:이나|나니|나나요|나는|나|해요|해줘|해|하니|하나요|할까|이)?|추억|동영상|영상|사진|앨범|'
    r'꺼내(?:줄래|줘)?|찾아(?:줄래|줘)?|보여(?:줄래|줘)?|얘기(?:해줄래|해줘)?|이야기(?:해줄래|해줘)?|'
    r'말해(?:줄래|줘)?|들려(?:줄래|줘)?|알려(?:줄래|줘)?|회상|생각나|떠올라|떠올려|그리워|'
    r'그날|그때|예전에?|옛날에?|지난번|저번|우리둘이|우리같이|우리|함께|같이|'
    r'갔을때|했을때|봤을때|놀았을때|갔던|갔었|갔지|했던|하던|놀던|놀았던|뛰던|'
    r'먹었던|먹던|찍었던|찍은|봤던|보던|다녀온|갔다온|다녀왔던|갔어|어땠|어디였|뭐했|했지|였지')
_STOP = set('그 때 날 나는 나랑 내가 넌 너 너랑 너와 네가 나와 그날 주인 주인이 우리가 둘이 같이 함께 옛 예전 그때'
            ' 한 하나 대해 좀 더 얘기 말 이야기 그냥 지난 이번 있었던 있었어 어떤 장면 순간 있었지 가서 간 날의 가던 했어'
            ' 의 에 는 은 을 를 에는 이 가 와 과 도 좀 나 그 오던 내린 내리던 구경 보러 추억의 달 사진을 우리랑 기억이나 기억나니 해줘 있니 날짜 때는 같아 주렴 한번 날이 날을 날은 날에 날의 날도 날엔 첫날에 뭐 어디 언제 누구 무엇 어떤 어떻게 건 기억 기록 기록한 저장된 저장한 올린 올렸던 혹시 나니 나요 있어 주세요'
            ' 있었나 찾아봐 보고 싶어 보고싶어 생각 나 그거 때가 거기 정말 너무 가장 제일 최근 최근에 마지막 해 줄래 들려줘'.split())


def _topics(text):
    for phrase in ('첫눈','바닷가','해수욕장','벚꽃구경','생일파티','한강','산책','제주도','강릉'):
        text = re.sub(r'\s*'.join(phrase),phrase,text)
    text = re.sub(r'처음\s*(?:만난|만났던)', '첫만남', text)
    text = re.sub(r'(그|이)\s*날',r'\1날',text)
    chunks = []
    for w in text.split():
        for part in _FILL.sub(' ', _concept(w)).split():
            if part in _STOP:
                continue
            raw = part
            for _ in range(2):
                shorter = _PARTICLE.sub('',part)
                if (len(shorter)<2 and shorter not in {'공','눈','꽃','집','비','산','강','옷','춤','달','밤'}) or shorter==part:
                    break
                part=shorter
            if part not in _STOP and part not in {'에서','에는','으로','나요','한테'}:
                chunks.append((raw,part))
    # Adjacent one-syllable fragments from voice input can form a location.
    tokens=[]
    for original,word in chunks:
        if len(word)==1 and tokens and len(tokens[-1][1])==1:
            old=tokens.pop()
            tokens.append((old[0]+original,old[1]+word))
        else:tokens.append((original,word))
    return tokens


def match(items, prompt, *, pin=0, recent=0):
    """Return at most one original card. The caller owns any conversation state."""
    if pin and pin>0:
        return _by_id(items,pin,'직접 선택한 추억')
    prompt = str(prompt or '')[:1000]
    key = _compact(prompt)
    if not key or _IGNORE.search(key) or key in {'오늘','어제','그제','올해','작년','지금','안녕','고마워'}:
        return _result(None,False,'검색 요청 없음')
    if len(key)<=20 and _FOLLOW.fullmatch(key):
        return _by_id(items,recent,'바로 앞 추억을 가리킨 질문') if recent and recent>0 else _result(None,True,'앞서 선택한 추억이 없음')
    if _NORMAL.search(key):
        return _result(None,False,'현재 대화 또는 앞으로의 계획')
    text, fields, seasons = _calendar(prompt)
    dated = bool(fields or seasons)
    recall_end = _RECALL_END.search(text)
    words = _topics(text[:recall_end.start()] if recall_end else text)
    asking = bool(_CUE.search(key) or (recall_end and (words or dated)))
    bare = bool(re.fullmatch(r'(?:우리)?(?:(?:가장|제일)?(?:최근에?|마지막|최신|오래된|첫))?(?:추억|기록)(?:을|이|하나|한개)?(?:보여줘|알려줘|얘기해줘|들려줘|꺼내줘|찾아줘|있어|보자)?',key))
    if dated and not key.startswith(('오늘','어제','그제')):
        asking=True
    asking = asking or bare
    if not words and not bare and (not dated or not asking):
        return _result(None,asking,'구체적인 단서가 없음')
    # Ordinary statements need a distinctive phrase, not just a shared noun.
    if not asking and (len(key)<4 or key.startswith(('오늘','방금','지금','아까'))):
        return _result(None,False,'일상 대화')
    best=None
    best_rank=None
    reason=''
    for item in items:
        day=item.get('day') or ''
        if not _fits(day,fields,seasons):
            continue
        title=_concept(_compact(item.get('title')))
        note=_concept(_compact(item.get('note')))
        if not bare:
            title_hits=0
            score=0
            used=[]
            for original,term in words:
                if len(term)<2 and term not in {'첫','공','눈','꽃','집','비','산','강','옷','춤','달','밤'}:
                    continue
                token=next((q for q in (original,term) if q in title or q in note),None)
                if not token:
                    break
                title_hits+=int(token in title)
                score+=len(token)
                used.append(term)
            else:
                if words and not used:
                    continue
                exact = bool(title and title==''.join(used))
                if not asking and not (exact or (len(used)>=2 and score>=4) or score>=5):
                    continue
                rank=(int(exact),title_hits,score,str(day),item['id'])
                if best_rank is None or rank>best_rank:
                    best=item
                    best_rank=rank
                    reason='제목 일치' if exact else '제목 단서' if title_hits else '메모 단서' if used else '기록 날짜'
                    if dated:
                        reason=('날짜' if fields else '계절')+(' 및 '+reason if used else ' 일치')
            continue
        rank=(str(day),item['id'])
        if best_rank is None or (rank<best_rank if '오래된' in key or '첫' in key else rank>best_rank):
            best,best_rank=item,rank
            reason='요청한 순서의 추억'
    if not best:
        return _result(None,asking,'일치하는 추억이 없음')
    return _result(best,asking,reason)
