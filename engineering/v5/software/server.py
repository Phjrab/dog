"""Local home server. Run: python server.py [serve|pair|reset]."""
import argparse
from datetime import datetime
import ipaddress
import os
import secrets
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, Response, abort, jsonify, request, send_file
import archive
import local_ai
import avatar
import covers
import places
import keepsakes
import routines
from werkzeug.exceptions import HTTPException

from drive.ipc import call as drive_call, Refused, ACTIONS
from store import ( SESSION_SECONDS, PUBLIC_KEYS, connect, init, digest,
                   get, put, issue_pairing, pair, cards, presence, recall)

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parent / 'outputs'
FALLBACK = HERE.parents[2] / 'docs' / 'modeling' / 'review-3.png'
DEFAULT_ORIGIN = 'http://127.0.0.1:8765'


def status(storage, proc=Path('/proc/device-tree/model'), thermal=Path('/sys/class/thermal')):
    try:
        model = proc.read_text().strip('\x00\n')
    except (OSError, UnicodeError):
        model = ''
    temp = None
    if 'Jetson' in model:
        for zone in thermal.glob('thermal_zone*'):
            try:
                if (zone/'type').read_text().strip() == 'cpu-thermal':
                    temp = round(int((zone/'temp').read_text()) / 1000, 1)
                    break
            except (OSError, ValueError):
                continue
    return dict(model=model if 'Jetson' in model else '로컬 서버',
                temperature=temp, free_gb=round(shutil.disk_usage(storage).free / 10**9, 1))


def text_value(data, key, limit, mandatory=False):
    value = data.get(key, '')
    if not isinstance(value, str) or len(value) > limit or (mandatory and not value.strip()):
        abort(400, '내용과 글자 수를 확인해 주세요.')
    return value.strip()


def payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, '요청 형식을 확인해 주세요.')
    return data


def create_app(home=None, origin=None, output=None):
    origin = origin or os.environ.get('MALTESE_ORIGIN', DEFAULT_ORIGIN)
    allowed = urlsplit(origin)
    secure = allowed.scheme == 'https'
    path = init(home)
    assets = Path(output or OUTPUT)
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 64 * 1024
    app.config['MAX_FORM_MEMORY_SIZE'] = 256 * 1024
    app.config['MAX_FORM_PARTS'] = 8
    cookie = '__Host-maltese' if secure else 'maltese_local'

    @app.before_request
    def authenticate():
        if request.endpoint=='add':
            request.max_content_length=archive.VIDEO_LIMIT+archive.MIB
        elif request.endpoint in ('place_render','place_save'):
            request.max_content_length=9*archive.MIB
        elif request.endpoint=='cover_render':
            request.max_content_length=covers.MAX_BYTES
            request.max_form_parts=covers.MAX_PHOTOS+3
        elif request.endpoint=='cover_save':
            request.max_content_length=6*archive.MIB
        elif request.endpoint=='avatar_action':
            request.max_content_length=avatar.MAX+archive.MIB
        elif request.endpoint=='listen':
            request.max_content_length=480000
        if request.host != allowed.netloc or request.scheme != allowed.scheme:
            abort(403, '등록된 서버 주소로 접속해 주세요.')
        if request.method not in ('GET', 'HEAD'):
            if request.endpoint == 'phone':
                if request.headers.get('Origin'):
                    abort(403)
                return
            if request.headers.get('Origin') != origin or request.headers.get('X-Maltese-UI') != '1':
                abort(403, '관리 화면에서 다시 시도해 주세요.')
        if request.endpoint in ('static', 'main', 'login', 'poster'):
            return
        token = request.cookies.get(cookie, '')
        with connect(path) as db:
            valid = db.execute('SELECT 1 FROM sessions WHERE token=? AND expires>?',
                               (digest(token), int(time.time()))).fetchone()
            if not valid:
                abort(401, '기기 연결이 필요합니다.')

    @app.after_request
    def headers(response):
        response.headers.update({
            'Cache-Control': 'private, no-store',
            'Content-Security-Policy': "default-src 'self'; base-uri 'none'; object-src 'none'; "
                                       "frame-ancestors 'none'; form-action 'self'; img-src 'self' blob:; "
                                       "style-src 'self'; script-src 'self'; connect-src 'self' blob:; media-src 'self' blob:",
            'X-Content-Type-Options': 'nosniff',
            'Referrer-Policy': 'no-referrer',
            'Cross-Origin-Resource-Policy': 'same-origin',
            'Permissions-Policy': 'camera=(), microphone=(self), geolocation=()',
        })
        if secure:
            response.headers['Strict-Transport-Security']='max-age=86400'
        return response

    @app.errorhandler(HTTPException)
    def error(exc):
        desc = '요청이 너무 커요. 사진은 8 MiB, 영상은 64 MiB까지 가능해요.' if exc.code == 413 else exc.description
        return jsonify(error=desc), exc.code

    @app.get('/')
    def main():
        return app.send_static_file('index.html')

    @app.get('/poster')
    def poster():
        file = assets / 'greeting-poster.png'
        return send_file(file if file.is_file() else FALLBACK, mimetype='image/png')

    @app.get('/api/video')
    def video():
        file = assets / 'greeting.mp4'
        if not file.is_file():
            abort(404)
        return send_file(file, mimetype='video/mp4', conditional=True)

    @app.post('/api/login')
    def login():
        code = text_value(payload(), 'code', 8, True)
        with connect(path, True) as db:
            token = pair(db, code)
        if not token:
            abort(401, '연결 번호가 맞지 않거나 만료됐어요. 새 번호를 발급해 주세요.')
        response = jsonify(ok=True)
        response.set_cookie(cookie, token, max_age=SESSION_SECONDS, httponly=True,
                            secure=secure, samesite='Strict', path='/')
        return response

    @app.post('/api/logout')
    def logout():
        with connect(path, True) as db:
            put(db, portrait_until=0)
            db.execute('DELETE FROM sessions WHERE token=?', (digest(request.cookies[cookie]),))
        response = jsonify(ok=True)
        response.delete_cookie(cookie, secure=secure, samesite='Strict', httponly=True, path='/')
        return response

    @app.post('/api/pair')
    def link():
        with connect(path, True) as db:
            return jsonify(code=issue_pairing(db))

    @app.post('/api/revoke-others')
    def revoke_others():
        with connect(path,True) as db:
            db.execute('DELETE FROM sessions WHERE token<>?',(digest(request.cookies[cookie]),))
            put(db,phone_hash='',pair_hash='',pair_until=0,avatar_until=0, portrait_until=0)
        return jsonify(ok=True)

    @app.get('/api/state')
    def state():
        with connect(path) as db:
            data = {key: get(db, key) for key in PUBLIC_KEYS}
            data['ble'] = time.time() - int(data.pop('ble_seen')) < 16
            data['server'] = status(path.parent)
            data.update(phone=bool(get(db, 'phone_hash')), video=(assets/'greeting.mp4').is_file(),
                        tls=secure, movie_upload=bool(archive.ffmpeg()), memories=cards(db))
            current = datetime.now()
            data['routines'] = routines.snapshot(db, current)
            data['place'] = places.state(db)
            data['avatar'] = avatar.summary(db)
            data['cover'] = dict(covers.scenery(current), revision=covers.revision(db))
            greeting_day = get(db, 'welcome_day')
            data['greeting_motion'] = get(db,'arrival_ns','0') != '0'
            if greeting_day and greeting_day != data['routines']['today']:
                data.update(message='',highlight='0')
            data['occasions'] = keepsakes.occasions(data['memories'], current.date())
            data['devices'] = db.execute('SELECT COUNT(*) FROM sessions WHERE expires>?',
                                         (int(time.time()),)).fetchone()[0]
            return jsonify(data)

    @app.post('/api/routines')
    def update_routines():
        changes = payload()
        with connect(path, True) as db:
            routines.save(db, changes)
            return jsonify(routines.snapshot(db, datetime.now()))

    @app.post('/api/simulate')
    def simulate_greeting():
        values = payload()
        if set(values) != {'ticket'} or type(values['ticket']) is not str or len(values['ticket']) != 24:
            abort(400, '시뮬레이션 상태를 다시 확인해 주세요.')
        try:
            return jsonify(drive_call(path, 'simulate', action='greet', ticket=values['ticket'])), 202
        except Refused as error:
            abort(409, str(error))

    @app.get('/api/rehearse/<action>')
    def rehearse(action):
        # Previewing a personal GLB never calls the USB or simulation service.
        from drive import planner
        if action not in planner.ACTIONS:
            abort(404)
        frames=planner.plan(planner.calibration(),action)
        return jsonify(hz=planner.HZ,poses=[list(f.degrees) for f in frames])

    @app.get('/api/motion')
    def motion():
        return jsonify(drive_call(path,'motion'))

    @app.get('/api/drive')
    def drive_state():
        return jsonify(drive_call(path))

    @app.post('/api/drive')
    def drive_command():
        data = payload()
        action = data.get('action')
        try:
            if action == 'stop' and set(data) == {'action'}:
                return jsonify(drive_call(path, 'stop'))
            if (action in ACTIONS and set(data) == {'action', 'ticket'}
                    and type(data['ticket']) is str and len(data['ticket']) == 24):
                return jsonify(drive_call(path, 'play', action=action, ticket=data['ticket'])), 202
        except Refused as error:
            abort(409, str(error))
        abort(400, '허용된 동작을 선택하세요.')

    @app.post('/api/name')
    def name():
        nickname = text_value(payload(), 'name', 12, True)
        with connect(path, True) as db:
            put(db, name=nickname)
        return jsonify(ok=True)

    @app.post('/api/presence')
    def checkin():
        state = payload().get('state')
        if state not in ('home', 'away'):
            abort(400)
        with connect(path, True) as db:
            return jsonify(changed=presence(db, state, 'dashboard'))

    @app.route('/api/phone-token', methods=['POST', 'DELETE'])
    def phone_token():
        token = secrets.token_urlsafe(32) if request.method == 'POST' else ''
        with connect(path, True) as db:
            put(db, phone_hash=digest(token) if token else '')
        return jsonify(token=token)

    @app.post('/api/phone/<action>')
    def phone(action):
        # Phone automation sends only an arrival/departure. It cannot read memories.
        header = request.headers.get('Authorization', '')
        if not header.startswith('Bearer ') or action not in ('home','away'):
            abort(403)
        with connect(path, True) as db:
            if not secrets.compare_digest(get(db, 'phone_hash'), digest(header[7:])):
                abort(403)
            presence(db, action, 'phone')
        return Response(status=204)

    @app.post('/api/recall')
    def chat():
        data = payload()
        prompt = text_value(data, 'query', 120)
        memory = data.get('id', 0)
        if type(memory) is not int or not 0 <= memory < 2**53:
            abort(400)
        with connect(path, True) as db:
            manual = routines.manual_only(db)
            if manual and not memory:
                return jsonify(reply='앨범에서 이야기할 추억을 직접 골라 줘.', id=0)
            reply = recall(db, prompt, memory)
            if reply['id'] and not manual:
                put(db, highlight=reply['id'], message=reply['reply'], welcome_day='')
        return jsonify(reply)

    @app.post('/api/memories')
    def add():
        return archive.add(path,text_value)

    @app.get('/api/memories/<int:number>/photo')
    def photo(number):
        column = 'thumb' if request.args.get('size') == 'small' else 'photo'
        with connect(path) as db:
            row = db.execute(f'SELECT {column} FROM memories WHERE id=?', (number,)).fetchone()
            if not row or not row[0]:
                abort(404)
            return Response(row[0], mimetype='image/jpeg')

    @app.post('/api/memories/<int:number>/edit')
    def edit_memory(number):
        data=payload()
        title=text_value(data,'title',56,True)
        note=text_value(data,'note',480)
        day=archive.date_input(text_value(data,'day',10,True))
        with connect(path,True) as db:
            if not db.execute('UPDATE memories SET title=?, note=?, day=? WHERE id=?',
                              (title,note,day,number)).rowcount:
                abort(404)
            if get(db,'highlight')==str(number):
                put(db,message='',highlight=0)
        return jsonify(ok=True)

    @app.delete('/api/memories/<int:number>')
    def delete(number):
        with connect(path, True) as db:
            if not db.execute('DELETE FROM memories WHERE id=?', (number,)).rowcount:
                abort(404)
            if get(db, 'highlight') == str(number):
                put(db, message='', highlight=0)
        return jsonify(ok=True)
    @app.get('/api/senses')
    def sensor_state():
        return jsonify(drive_call(path,'senses'))

    @app.post('/api/touch')
    def touch():
        if payload():
            abort(400)
        try:
            return jsonify(drive_call(path,'touch'))
        except Refused as exc:
            abort(409,str(exc))

    @app.post('/api/face')
    def face():
        params=payload()
        if (set(params)!={'x','y'} or any(type(v) not in (float,int) or not 0<=v<=1 for v in params.values())):
            abort(400)
        try:
            return jsonify(drive_call(path,'face',**params))
        except Refused as exc:
            abort(409,str(exc))

    keepsakes.attach(app,path)
    local_ai.attach(app,path)
    archive.attach(app,path)
    avatar.attach(app,path)
    covers.attach(app,path)
    places.attach(app,path)
    return app


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=('serve', 'pair', 'reset'), default='serve')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--cert', type=Path)
    parser.add_argument('--key', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    path = init()
    if args.action == 'reset':
        with connect(path, True) as db:
            db.execute('DELETE FROM sessions')
            put(db, phone_hash='', pair_hash='', pair_until=0, avatar_until=0, portrait_until=0)
        print('모든 기기 연결과 휴대폰 자동화 키를 해제했습니다. 추억은 그대로 유지됩니다.')
        return
    if args.action == 'pair':
        with connect(path, True) as db:
            print('새 기기 연결 번호 (10분, 한 번만 사용 가능)', issue_pairing(db))
        return
    try:
        address = ipaddress.IPv4Address(args.host)
    except ValueError:
        parser.error('Use a loopback or private IPv4 address.')
    private = any(address in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
    if not (address.is_loopback or private) or not 1024 <= args.port <= 65535:
        parser.error('Choose a specific loopback or private IPv4 address and a port from 1024 to 65535.')
    if private and not (args.cert and args.key) or bool(args.cert) != bool(args.key):
        parser.error('LAN requires --cert and --key. Use loopback for local development.')
    scheme = 'https' if args.cert else 'http'
    origin = f'{scheme}://{address}:{args.port}'
    os.environ['MALTESE_ORIGIN'] = origin
    print(f'접속 주소 {origin}\n새 연결 번호는 다른 터미널에서 python server.py pair 로 발급하세요.', flush=True)
    cmd = [sys.executable, '-m', 'gunicorn', '--chdir', str(HERE), '--bind', f'{address}:{args.port}',
           '--no-control-socket', '--workers', '1', '--threads', '4', '--limit-request-field_size', '8190',
           '--forwarded-allow-ips', '']
    if args.cert:
        cmd.extend(['--certfile', str(args.cert.resolve()), '--keyfile', str(args.key.resolve())])
    os.execv(sys.executable, cmd + ['server:create_app()'])


if __name__ == '__main__':
    run()
