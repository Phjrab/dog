"""Short, local, newline-delimited JSON on an owner-only Unix socket."""
import fcntl
import json
import os
from pathlib import Path
import socket
import socketserver
import sqlite3
import time

from routines import is_quiet
from .control import Refused
from .planner import ACTIONS

OFFLINE = dict(mode='offline', phase='offline', manual=False, arrival=False, ticket='')


def address(db):
    return str(Path(db).with_name('drive.sock'))


def message(conn):
    buffer = bytearray()
    while len(buffer) < 2048:
        more = conn.recv(2048)
        if not more:
            break
        buffer.extend(more)
        if b'\n' in buffer:
            break
    if len(buffer) > 2048 or not buffer.endswith(b'\n'):
        raise ValueError('invalid IPC frame')
    obj = json.loads(buffer)
    if not isinstance(obj, dict):
        raise ValueError('invalid IPC object')
    return obj


def write(conn, data):
    conn.sendall(json.dumps(data, separators=(',', ':')).encode('ascii') + b'\n')


def call(db, command='status', **fields):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(.12 if command == 'motion' else .35)
            sock.connect(address(db))
            write(sock, dict(command=command, **fields))
            result = message(sock)
            if command == 'motion' and not fields and 'refused' in result:
                raise ValueError('motor service does not support pose telemetry')
    except (OSError, ValueError):
        if command == 'motion':
            return dict(mode='offline', phase='offline', result='', action='', run='',
                        done=0, frames=0, now_ms=round(time.monotonic()*1000, 3),
                        stale=True, samples=[])
        if command == 'senses':
            from senses import offline
            return offline()
        if command == 'status':
            return dict(OFFLINE)
        raise Refused('모터 서비스가 응답하지 않아요. 실기에서는 물리 차단기를 사용하세요.') from None
    if 'refused' in result:
        raise Refused(result['refused'])
    return result


def dispatch(control, data):
    cmd = data.get('command')
    if cmd == 'motion' and len(data) == 1:
        return control.motion()
    if cmd in ('status', 'stop') and len(data) == 1:
        return control.status() if cmd == 'status' else control.stop()
    if cmd == 'senses' and len(data) == 1:
        return control.senses.status()
    if cmd == 'touch' and len(data) == 1:
        return control.senses.demo('pet')
    if cmd == 'face' and set(data) == {'command', 'x', 'y'}:
        return control.senses.demo('look', data['x'], data['y'])
    if cmd == 'allow' and set(data) == {'command', 'source', 'seconds'}:
        return control.allow(data['source'], data['seconds'])
    if cmd == 'simulate' and set(data) == {'command','action','ticket'} and data['action'] == 'greet':
        # Recheck at the serial owner, even if the page saw a simulator before a service restart.
        if control.link.hardware:
            raise Refused('이 인사 미리보기는 시뮬레이션에서만 사용할 수 있어요.')
        return control.start('greet', data['ticket'])
    if cmd == 'play' and set(data) == {'command','action','ticket'} and data['action'] in ACTIONS:
        return control.start(data['action'], data['ticket'])
    raise Refused('요청 형식이 올바르지 않습니다.')


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(.12)
        try:
            data = message(self.request)
            if (data.get('command') in ('touch', 'face') or
                    (data.get('command') == 'allow' and data.get('source') != 'dashboard')):
                # A setting may have changed between polling ticks. Never delay a stop for SQL.
                self.server.arrivals.poll(self.server.control)
            response = dispatch(self.server.control, data)
        except Refused as error:
            response = dict(refused=str(error))
        except (OSError, TypeError, ValueError):
            response = dict(refused='잘못된 요청입니다.')
        try:
            write(self.request, response)
        except OSError:
            pass


class Arrivals:
    """Observe committed DB transitions, without holding a DB lock inside the PWM loop."""
    def __init__(self, db):
        self.path = str(db)
        self.started = time.time()
        self.seen, _, self.initial_quiet = self.read()

    def read(self):
        db = sqlite3.connect(self.path, timeout=.025)
        try:
            db.execute('BEGIN')
            row = dict(db.execute("SELECT key,value FROM settings WHERE key IN ('arrival_ns','presence')"))
            return int(row.get('arrival_ns', '0')), row.get('presence'), is_quiet(db)
        finally:
            db.close()

    def poll(self, control):
        try:
            stamp, state, quiet = self.read()
        except (sqlite3.Error, ValueError):
            control.set_quiet(True)
            self.started = time.time()
            return
        control.set_quiet(quiet)
        if stamp <= self.seen:
            return
        self.seen = stamp
        when = stamp / 1e9
        if not quiet and state == 'home' and when >= self.started:
            try:
                control.start('greet', arrival_at=when)
            except Refused:
                pass  # No permit or busy. Discard this transition; never enqueue it.


class Service(socketserver.UnixStreamServer):
    def __init__(self, db, control):
        self.control = control
        self.arrivals = Arrivals(db)
        control.set_quiet(self.arrivals.initial_quiet)
        self.db = db
        pathname = address(db)
        if os.path.lexists(pathname):
            os.unlink(pathname)  # Exclusive lock acquired before creating this service.
        super().__init__(pathname, Handler)
        os.chmod(pathname, 0o600)
        self.timeout = .075

    def run(self, shutdown):
        tick = time.monotonic()
        while not shutdown.is_set():
            self.handle_request()
            if time.monotonic() >= tick:
                self.arrivals.poll(self.control)
                tick = time.monotonic()+.16

    def server_close(self):
        super().server_close()
        Path(address(self.db)).unlink(missing_ok=True)


def claim(db):
    lock = Path(db).with_name('drive.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        raise Refused('다른 모터 서비스가 이미 실행 중입니다.') from None
    return lock
