"""Home-only, single household store. No credential is sent with display state."""
import hashlib
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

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
    return [dict(r) for r in db.execute(
        '''SELECT id,title,note,day,photo IS NOT NULL AS photo,
           COALESCE(a.duration,0) AS duration FROM memories m
           LEFT JOIN media a ON a.memory=m.id ORDER BY day DESC,id DESC''')]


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
        previous = int(get(db, 'highlight', 0))
        start = next((i + 1 for i, m in enumerate(items) if m['id'] == previous), 0)
        item = items[start % len(items)]
    if item is None:
        return {'reply': '그 기억을 찾지 못했어요. 사진 제목이나 메모에 쓴 낱말을 말해 주세요.', 'id': 0}
    detail = item['note'][:96] + ('…' if len(item['note']) > 96 else '')
    text = f'“{item["title"]}” 기억나요? '
    text += f'그때 이렇게 적어 줬어요. “{detail}”' if detail else ('그날의 영상을 같이 봐요.' if item['duration'] else '그날 찍은 사진을 같이 봐요.')
    return {'reply': text, 'id': item['id']}


def presence(db, state, source, now=None):
    """Return False on duplicates. BLE absence can clear only an earlier BLE arrival."""
    prior = get(db, 'presence')
    if source == 'ble' and state == 'away' and get(db, 'source') != 'ble':
        return False
    if state == prior and get(db, 'source') == source:
        return False
    changed = int(time.time()) if now is None else int(now)
    if state == 'home':
        result = recall(db) if cards(db) else {'reply': '기다렸어요. 오늘 하루는 어땠어요?', 'id': 0}
        message = '다녀왔어요? ' + result['reply']
    else:
        result, message = {'id': 0}, '조심히 다녀와요. 돌아오면 꼬리를 흔들며 반겨 줄게요.'
    if prior != state:
        if state == 'home':
            # The separate PWM service reacts only to new, committed transitions.
            put(db, arrival_ns=time.time_ns() if now is None else changed * 10**9)
        put(db, changed=changed, presence=state, source=source,
            message=message, highlight=result['id'])
        return True
    if source != 'ble':
        put(db, source=source)
    return False
