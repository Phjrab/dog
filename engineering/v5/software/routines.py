"""Household preferences. All clients follow the home server's local clock."""
from datetime import datetime
import re


_FLAGS = ('manual_only', 'quiet_now', 'quiet_enabled')
_TIMES = {'quiet_start': '22:00', 'quiet_end': '07:00'}
_CLOCK = re.compile(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]')


def manual_only(db):
    from store import get
    return get(db, 'manual_only') == '1'


def _read(db):
    rows = dict(db.execute("""SELECT key,value FROM settings WHERE key IN
                         ('manual_only','quiet_now','quiet_enabled','quiet_start','quiet_end')"""))
    values = {key: rows.get(key) == '1' for key in _FLAGS}
    values.update({key: rows.get(key, default) for key, default in _TIMES.items()})
    return values


def _scheduled(values, clock):
    if not values['quiet_enabled']:
        return False
    start, end = values['quiet_start'], values['quiet_end']
    return start <= clock < end if start < end else clock >= start or clock < end


def is_quiet(db, now=None):
    current = datetime.now() if now is None else datetime.fromtimestamp(now)
    values = _read(db)
    return values['quiet_now'] or _scheduled(values, current.strftime('%H:%M'))


def snapshot(db, current):
    values = _read(db)
    clock = current.strftime('%H:%M')
    timed = _scheduled(values, clock)
    return dict(values, quiet=values['quiet_now'] or timed, scheduled=timed,
                today=current.date().isoformat(), clock=clock, zone=current.astimezone().tzname())


def save(db, changes):
    """A partial update avoids overwriting another device's unrelated edits."""
    from flask import abort
    from store import put
    before = _read(db)
    if not changes or changes.keys() - before.keys():
        abort(400, '설정 항목을 확인해 주세요.')
    for key, value in changes.items():
        if key in _FLAGS:
            if type(value) is not bool:
                abort(400, '켜기 또는 끄기를 선택해 주세요.')
        elif not isinstance(value, str) or not _CLOCK.fullmatch(value):
            abort(400, '시간을 시와 분으로 입력해 주세요.')
    updated = before | changes
    if updated['quiet_start'] == updated['quiet_end']:
        abort(400, '시작과 끝을 서로 다른 시각으로 골라 주세요.')
    patch = {k: int(v) if k in _FLAGS else v for k,v in changes.items()}
    if updated['manual_only'] != before['manual_only']:
        # Never leave a quote from an earlier arrival on a paired screen.
        patch.update(message='', highlight=0)
    if any(k.startswith('quiet_') for k in changes) and (
            updated['quiet_now'] or _scheduled(updated, datetime.now().strftime('%H:%M'))):
        patch['arrival_ns'] = 0
    put(db, **patch)
