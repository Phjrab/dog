"""Home-only, single household store. No credential is sent with display state."""
import hashlib
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from keepsakes import occasions

PUBLIC_KEYS = ('name', 'presence', 'source', 'changed', 'message', 'highlight', 'ble_seen')
MAX_MEMORIES = 250
SESSION_SECONDS = 30 * 24 * 3600


def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def get(db, key, default=''):
    row = db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
    return row[0] if row else default


def put(db, **values):
    db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',
                   [(k, str(v)) for k, v in values.items()])


def init(root=None):
    root = Path(root or os.getenv('MALTESE_HOME', '~/.local/share/maltese-v5')).expanduser().resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise RuntimeError('Choose a dedicated owner-only data directory (0700).')
    path = root / 'home.sqlite3'
    with sqlite3.connect(path) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript("""
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS memories(
              id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, note TEXT NOT NULL,
              day TEXT NOT NULL, photo BLOB, thumb BLOB);
            CREATE TABLE IF NOT EXISTS media(
              memory INTEGER PRIMARY KEY REFERENCES memories(id) ON DELETE CASCADE,
              fingerprint TEXT NOT NULL UNIQUE, video BLOB, duration INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS cover(
              slot INTEGER PRIMARY KEY CHECK(slot=1), revision TEXT NOT NULL, art BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS memory_marks(
              memory INTEGER PRIMARY KEY REFERENCES memories(id) ON DELETE CASCADE,
              favorite INTEGER NOT NULL DEFAULT 0 CHECK(favorite IN (0,1)),
              anniversary INTEGER NOT NULL DEFAULT 0 CHECK(anniversary IN (0,1)));
            INSERT OR IGNORE INTO settings VALUES('name','솜이'),('presence','unknown'),
              ('changed','0'),('highlight','0'),('ble_seen','0');
        """)
    db.close()
    return path


@contextmanager
def connect(path, write=False):
    db = sqlite3.connect(path, isolation_level=None, timeout=8)
    db.execute("PRAGMA foreign_keys=ON")
    db.row_factory = sqlite3.Row
    try:
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def issue_pairing(db):
    code = f'{secrets.randbelow(10**8):08d}'
    put(db, pair_hash=digest(code), pair_until=int(time.time())+600, attempts=0)
    return code


def pair(db, code):
    now = int(time.time())
    if now >= int(get(db, 'pair_until', 0)) or int(get(db, 'attempts', 0)) >= 5:
        return None
    if not secrets.compare_digest(get(db, 'pair_hash'), digest(code)):
        put(db, attempts=int(get(db, 'attempts', 0))+1)
        return None
    put(db, pair_hash='', pair_until=0)
    token = secrets.token_urlsafe(32)
    db.execute('DELETE FROM sessions WHERE expires<=?', (now,))
    db.execute('INSERT INTO sessions VALUES(?,?)', (digest(token), now+SESSION_SECONDS))
    return token


def cards(db):
    rows = db.execute(
        '''SELECT id,title,note,day,photo IS NOT NULL AS photo,
           COALESCE(a.duration,0) AS duration,k.favorite,k.anniversary FROM memories m
           LEFT JOIN media a ON a.memory=m.id
           LEFT JOIN memory_marks k ON k.memory=m.id ORDER BY day DESC,id DESC''')
    return [dict(r, favorite=bool(r['favorite']), anniversary=bool(r['anniversary']))
            for r in rows]


def _next(items, previous):
    start = next((i + 1 for i, m in enumerate(items) if m['id'] == previous), 0)
    return items[start % len(items)]


def recall(db, query='', memory_id=0):
    items = cards(db)
    if not items:
        return {'reply': '우리의 첫 추억을 남겨 볼까요? 사진이나 한 줄이면 충분해요.', 'id': 0}
    if memory_id:
        item = next((m for m in items if m['id'] == memory_id), None)
    elif query:
        # Bi-grams make simple Korean queries with attached particles useful offline.
        parts = re.findall(r'[가-힣a-z0-9]+', query.casefold())
        grams = {w[i:i+2] for w in parts for i in range(len(w)-1)}
        def score(m):
            title, note = m['title'].casefold(), m['note'].casefold()
            return sum((3 if q in title else 0) + (1 if q in note else 0)
                       for q in set(parts) | grams if q)
        item = max(items, key=score)
        if not score(item):
            item = None
    else:
        item = _next(items, int(get(db, 'highlight', 0)))
    if item is None:
        return {'reply': '그 기억을 찾지 못했어요. 사진 제목이나 메모에 쓴 낱말을 말해 주세요.', 'id': 0}
    return _story(item)


def _story(item, years=None):
    detail = item['note'][:96] + ('…' if len(item['note']) > 96 else '')
    text = f'“{item["title"]}” 기억나?'
    if years:
        text += f' {years}년 전 오늘이야.'
    if detail:
        text += f' 그때 이렇게 적어 줬어. “{detail}”'
    elif item['duration']:
        text += ' 그날 영상을 같이 볼까?'
    elif item['photo']:
        text += ' 그날 찍은 사진을 같이 볼까?'
    return {'reply': text, 'id': item['id']}


def _welcome(db, today, automatic):
    cutoff = today.isoformat()
    items = [m for m in cards(db) if m['day'] <= cutoff] if automatic else []
    if not items:
        return {'reply': '기다렸어. 오늘 하루는 어땠어?', 'id': 0}
    events = {e['id']: e['years'] for e in occasions(items, today) if not e['days']}
    marked = ([m for m in items if m['id'] in events] or
              [m for m in items if m['favorite']])
    if not marked:
        return _story(_next(items, int(get(db, 'highlight', 0))))
    # The away transition clears highlight, so rotate marked greetings independently.
    item = _next(marked, int(get(db, 'last_welcome', 0)))
    put(db, last_welcome=item['id'])
    return _story(item, events.get(item['id']))


def presence(db, state, source, now=None):
    """Return False on duplicates. BLE absence can clear only an earlier BLE arrival."""
    from routines import is_quiet, manual_only

    prior = get(db, 'presence')
    if source == 'ble' and state == 'away' and get(db, 'source') != 'ble':
        return False
    if state == prior:
        if source != 'ble' and get(db, 'source') != source:
            put(db, source=source)
        return False
    changed = int(time.time()) if now is None else int(now)
    quiet = is_quiet(db, changed)
    if state == 'home':
        result = _welcome(db, date.fromtimestamp(changed), not quiet and not manual_only(db))
        message = '어서 와! ' + result['reply']
        # Suppressed arrivals must never trigger a delayed gesture after quiet hours.
        arrival = time.time_ns() if now is None else changed * 10**9
        put(db, arrival_ns=0 if quiet else arrival)
    else:
        result = {'id': 0}
        message = '조심히 다녀와.' if quiet else '조심히 다녀와. 이따 또 보자!'
    put(db, changed=changed, presence=state, source=source,
        message=message, highlight=result['id'], welcome_day=date.fromtimestamp(changed).isoformat())
    return True
