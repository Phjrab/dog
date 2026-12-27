"""Per-memory marks and annual dates in the household server's local calendar."""
from calendar import monthrange
from datetime import date, timedelta
import re


def occasions(items, today):
    """Include the original day (year zero). Observe Feb 29 on Feb 28 in short years."""
    upcoming = []
    for item in items:
        if not item.get('anniversary'):
            continue
        try:
            start = date.fromisoformat(item['day'])
        except ValueError:
            # A malformed date in an older archive must not disable the dashboard.
            continue
        first_year = max(today.year, start.year)
        for year in (first_year, first_year + 1):
            if year > date.max.year:
                break
            day = min(start.day, monthrange(year, start.month)[1])
            event = date(year, start.month, day)
            if event >= today:
                upcoming.append(dict(id=item['id'], date=event.isoformat(),
                                     days=(event - today).days, years=year - start.year))
                break
    # Stable ordering preserves the existing album order on equal days.
    return sorted(upcoming, key=lambda event: event['days'])


def diary_question(items, prompt, today, *, pin=0, allowed=True):
    """Only handle explicit calendar and favourites queries. No model-generated dates."""
    key = re.sub(r'[\s?？!.,]', '', prompt)
    today_only = re.fullmatch(r'오늘(?:이|은)?(?:무슨날|어떤날|기념일)(?:이야|이지|인데|인가요|일까|있어|있니|알려줘|뭐야)?', key)
    agenda = re.fullmatch(r'(?:우리|다가오는|가장가까운|다음|이번)?기념일(?:이|은|을)?(?:언제|며칠|얼마나남았|뭐|있|날짜|보여줘|알려줘)?(?:야|지|어|이야|니|인지알려줘|일까|인가요)?', key)
    likes = re.fullmatch(r'(?:내가|우리)?(?:제일|가장)?(?:좋아하는|하트누른)추억(?:을|이)?(?:하나)?(?:보여줘|들려줘|뭐야|있어|꺼내줘)?', key)
    if not (today_only or agenda or likes):
        return None
    def answer(reply, number=0):
        return dict(reply=reply, engine='search', id=number, reason='좋아하는 추억' if likes else '기념일')
    if not allowed:
        return answer('앨범에서 함께 이야기할 추억을 직접 골라 줘.')
    if pin:
        items = [m for m in items if m['id'] == pin]
    if likes:
        favorite = next((m for m in items if m['favorite']), None)
        if not favorite:
            return answer('이 추억에는 아직 하트가 없어.' if pin else '아직 하트를 누른 추억이 없어.')
        return answer('하트를 남긴 “'+favorite['title']+'” 이야기를 같이 볼까?', favorite['id'])
    dates = occasions(items, today)
    if today_only:
        dates = [e for e in dates if e['days'] == 0]
    elif key.startswith('다음') and dates and dates[0]['days'] == 0:
        dates = occasions(items, today + timedelta(days=1)) if today < date.max else []
        for event in dates:
            event['days'] += 1
    if not dates:
        if pin:
            return answer('선택한 추억에 해당하는 기념일이 없어.')
        return answer('오늘로 표시한 기념일은 없어.' if today_only else '다가오는 기념일이 아직 없어.')
    event = dates[0]
    memory = next(m for m in items if m['id'] == event['id'])
    when = date.fromisoformat(event['date'])
    day = f'{when.month}월 {when.day}일'
    if event['days'] == 0:
        day = '오늘'
    elif event['days'] == 1:
        day = '내일'
    elif when.year != today.year:
        day = f'{when.year}년 '+day
    name = '“'+memory['title']+'”'
    milestone = str(event['years'])+'주년이야.' if event['years'] else '기념일이야.'
    return answer(f'{day}은 {name} {milestone}', event['id'])


def attach(app, path):
    from flask import abort, jsonify, request
    from store import connect

    @app.post('/api/memories/<int:number>/marks')
    def mark_memory(number):
        data = request.get_json(silent=True)
        if (not isinstance(data, dict) or not data or set(data) - {'favorite', 'anniversary'}
                or any(type(value) is not bool for value in data.values())):
            abort(400, '좋아하는 추억이나 기념일 표시를 확인해 주세요.')
        with connect(path, True) as db:
            if number >= 2**63 or not db.execute(
                    'SELECT 1 FROM memories WHERE id=?', (number,)).fetchone():
                abort(404, '추억을 찾지 못했어요.')
            db.execute('INSERT OR IGNORE INTO memory_marks(memory) VALUES(?)', (number,))
            # Each device only writes the switches it actually changed.
            db.execute('''UPDATE memory_marks SET favorite=COALESCE(?,favorite),
                          anniversary=COALESCE(?,anniversary) WHERE memory=?''',
                       (data.get('favorite'), data.get('anniversary'), number))
        return jsonify(ok=True)
