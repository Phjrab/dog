"""Jetson 설치 상태를 읽기 전용으로 확인합니다. 출력은 기구·전기 안전 승인을 대신하지 않습니다."""
import sys
if __name__ == '__main__':
    sys.dont_write_bytecode = True

import argparse
from importlib.machinery import PathFinder
import json
import os
from pathlib import Path
import re
import shutil
import stat

GIB = 1024 ** 3
OK, WARN, FAIL = '정상', '확인', '조치'
DEV = Path('/dev')
L4T = Path('/etc/nv_tegra_release')
DPKG = Path('/var/lib/dpkg/status')
MEMINFO = Path('/proc/meminfo')


def module(name):
    # Looking up Jetson.GPIO via importlib.util.find_spec would execute Jetson.__init__.
    paths = None
    for i, part in enumerate(name.split('.')):
        if i and paths is None:
            return None
        spec = PathFinder.find_spec(part, paths)
        if spec is None:
            return None
        paths = spec.submodule_search_locations
    return spec


def installed_versions():
    if not L4T.is_file():
        return '', ''
    with L4T.open('rt', encoding='ascii', errors='replace') as f:
        release = re.search(r'\bR(\d{2,3})\b.*?REVISION:\s*([\d.]{1,12})', f.readline(256))
    linux = 'R'+release[1]+'.'+release[2] if release else ''
    if DPKG.is_file():
        with DPKG.open('rt', encoding='utf8', errors='replace') as f:
            package, active, version = '', False, ''
            for line in f:
                if line.startswith('Package: '):
                    package, active, version = line.strip()[9:], False, ''
                elif line.strip() == 'Status: install ok installed':
                    active = True
                elif line.startswith('Version: '):
                    ver = re.match(r'Version: ([0-9.]{1,18})(?:[-+~]|\s|$)',line)
                    version = ver[1] if ver else ''
                if package == 'nvidia-jetpack' and active and version:
                    return linux, version
    return linux, ''


def memory():
    try:
        values = {}
        with MEMINFO.open() as f:
            for line in f:
                m = re.fullmatch(r'(MemTotal|MemAvailable):\s+(\d+) kB\s*',line)
                if m:
                    values[m[1]] = int(m[2]) * 1024
        return values['MemTotal'], values['MemAvailable']
    except (OSError, KeyError):
        return None


def ancestor(path):
    for p in (path, *path.parents):
        try:
            p.stat()
            return p
        except FileNotFoundError:
            if p.is_symlink():
                raise ValueError()
    raise ValueError()


def storage(add, home):
    # No mkdir, connect, SQL, probe files or socket operations.
    base = ancestor(home)
    if (not home.is_absolute() or home.is_symlink() or not base.is_dir() or
            not os.access(base, os.W_OK | os.X_OK)):
        add('DB 폴더', FAIL, 'MALTESE_HOME에 쓸 수 있는 전용 절대 경로를 지정하세요.')
        return
    if base != home:
        add('DB 폴더', OK, '첫 실행 전입니다. 상위 폴더에 생성 권한이 있습니다.')
    else:
        info = home.stat()
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            add('DB 폴더', FAIL, '서비스 계정 소유의 0700 전용 폴더를 사용하세요.')
            return
        add('DB 폴더', OK, '실행 계정 소유, 0700')
        for suffix in ('','-wal','-shm','-journal'):
            db = home/('home.sqlite3'+suffix)
            try:
                info = db.lstat()
            except FileNotFoundError:
                continue
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or not os.access(db,os.R_OK | os.W_OK)
                    or stat.S_IMODE(info.st_mode) != 0o600):
                add('DB 파일',FAIL,'서비스를 중지한 뒤 DB와 임시 파일의 소유자, 0600 권한, 링크를 확인하세요.')
                break
        else:
            add('DB 파일', OK, '기존 파일 권한을 확인했습니다.' if (home/'home.sqlite3').exists()
                else '첫 실행 전입니다. DB를 생성하지 않았습니다.')
    sock = home/'momo-llm.sock'
    if len(os.fsencode(sock.resolve(strict=False) if not sock.is_symlink() else sock)) > 102:
        add('로컬 소켓', FAIL, 'MALTESE_HOME을 짧은 경로로 옮기기 전에 백업과 경로를 확인하세요.')
    elif sock.is_symlink() or (sock.exists() and (not sock.is_socket() or sock.stat().st_uid != os.getuid())):
        add('로컬 소켓', FAIL, 'momo-llm.sock의 종류와 소유자를 점검하세요.')
    elif sock.is_socket():
        add('로컬 소켓', OK, '본인 소유 소켓이 있습니다. 서버 응답은 검사하지 않았습니다.')
    else:
        add('로컬 소켓', WARN, 'Qwen을 사용할 때만 python3 models.py serve를 별도 실행하세요.')


def disk(add, path, label, goal):
    free = shutil.disk_usage(ancestor(path)).free / GIB
    ok = free >= goal
    add(label, OK if ok else WARN, f'남은 공간 {free:.2f} GiB' +
        ('' if ok else f' · 작업 여유 {goal} GiB를 권장합니다.'))


def camera_nodes(add, camera):
    paths = [Path(camera)] if camera is not None else sorted(DEV.glob('video[0-9]*'))
    nodes = []
    for path in paths:
        try:
            p = path.resolve()
            if p.parent != DEV or not re.fullmatch(r'video[0-9]{1,4}', p.name):
                continue
            if stat.S_ISCHR(p.stat().st_mode) and os.access(p, os.R_OK | os.W_OK):
                nodes.append('/dev/'+p.name)
        except (OSError,RuntimeError):
            continue
    if nodes:
        add('카메라 경로', OK, ', '.join(nodes[:8]) + ' · 영상 노드와 B0520 일치 여부는 현장에서 확인하세요.')
    else:
        add('카메라 경로', WARN, '로컬 /dev/videoN 경로와 영상 그룹 권한을 확인하세요. 장치는 열지 않았습니다.')


def vision(add):
    cv = module('cv2')
    roots = [Path('/usr/share/opencv4/haarcascades'),Path('/usr/share/opencv/haarcascades')]
    if cv:
        roots.extend(Path(d)/'data' for d in cv.submodule_search_locations or ())
    model = 'haarcascade_frontalface_default.xml'
    found = cv and any((p/model).is_file() and os.access(p/model,os.R_OK) for p in roots)
    add('얼굴 분류기', OK if found else WARN,
        'OpenCV 및 정면 얼굴 XML 발견' if found else
        'OpenCV와 opencv-data 또는 호환되는 opencv-python-headless 설치를 확인하세요.')
    gpio = module('Jetson.GPIO')
    chip = any(p.is_char_device() and os.access(p,os.R_OK) for p in DEV.glob('gpiochip[0-9]*'))
    add('터치 GPIO', OK if gpio and chip else WARN, 'Jetson.GPIO와 GPIO 장치 노드 발견 · 핀 설정 미검사'
        if gpio and chip else 'Jetson.GPIO, GPIO 그룹과 udev 규칙을 점검하세요. BOARD 29 입력은 별도 검증하세요.')


def weights(add, base, verify):
    from models import FILES, valid
    for kind, label in (('chat','Qwen3'), ('speech','Whisper')):
        _,_,name,digest = FILES[kind]
        path = base/name
        if kind == 'speech' and 'MOMO_WHISPER_MODEL' in os.environ:
            path = Path(os.environ['MOMO_WHISPER_MODEL']).expanduser()
        custom = path != base/name
        if path.is_symlink() or not path.is_file() or not os.access(path,os.R_OK) or path.stat().st_size < 1:
            action = ('MOMO_WHISPER_MODEL에 읽을 수 있는 일반 파일을 지정하세요.' if custom
                      else f'파일과 권한을 확인하고 필요 시 python3 models.py install {kind}를 실행하세요.')
            add(label, WARN, action)
        elif custom:
            add(label, WARN, '별도 음성 모델을 지정했습니다. 출처와 해시를 독립 확인하세요.')
        elif verify:
            if valid(path,digest):
                add(label,OK,'고정된 SHA-256과 일치합니다.')
            else:
                add(label,FAIL,'모델 검증에 실패했습니다. 사용을 멈추고 원본과 설치 경로를 점검하세요.')
        else:
            add(label,OK,'일반 파일 발견 · 무결성 확인은 --verify-models')


def diagnose(camera=None, verify=False):
    rows = []
    def add(name,status,note):
        rows.append(dict(name=name,status=status,note=note))
    def attempt(label, fn, required=False):
        try:
            fn()
        except (OSError, ValueError, RuntimeError, ImportError, KeyError):
            add(label,FAIL if required else WARN,'경로와 권한을 점검하세요. 민감한 경로는 출력하지 않습니다.')
    python = sys.version_info[:2]
    add('Python', OK if python >= (3,10) else FAIL,
        f'{python[0]}.{python[1]} · 3.10 이상에서 서비스 환경을 사용하세요.')
    if os.getuid() == 0:
        add('실행 계정',WARN,'서비스를 실행할 일반 계정에서 다시 진단하세요.')
    def system():
        linux,jetpack = installed_versions()
        add('Jetson Linux', OK if linux else WARN, linux or 'Jetson의 nv_tegra_release를 확인하세요.')
        add('JetPack', OK if jetpack else WARN, jetpack or
            'nvidia-jetpack 메타패키지 미확인 · 개별 설치 여부는 NVIDIA 설치 안내를 참조하세요.')
    attempt('JetPack', system)
    ram = memory()
    if ram:
        total,available = (x/GIB for x in ram)
        add('메모리', OK if available >= 2 else WARN, f'가용 {available:.2f} / 전체 {total:.2f} GiB' +
            (' · 모델 시작 전 다른 작업을 줄이고 여유를 확인하세요.' if available < 2 else ''))
    else:
        add('메모리', WARN, 'Jetson에서 /proc/meminfo의 MemAvailable을 확인하세요.')
    def home():
        return Path(os.getenv('MALTESE_HOME','~/.local/share/maltese-v5')).expanduser()
    def base():
        return Path(os.getenv('MOMO_MODELS','~/.local/share/momo-models')).expanduser()
    attempt('DB 경로',lambda:storage(add,home()),True)
    attempt('추억 저장소',lambda:disk(add,home(),'추억 저장소',2))
    attempt('모델 저장소',lambda:disk(add,base(),'모델 저장소',2))
    for name, imp, required, hint in (
            ('Flask','flask',True,''), ('Pillow','PIL',True,''), ('SQLite','sqlite3',True,'Python의 sqlite3 지원을 확인하세요.'),
            ('Gunicorn','gunicorn',False,''), ('pySerial','serial',False,''),
            ('BLE','bleak',False,'BLE 태그 사용 시 bleak와 BlueZ를 준비하세요.')):
        found = module(imp)
        add(name,OK if found else FAIL if required else WARN,
            '모듈 발견' if found else hint or '실행 중인 환경에 requirements.txt를 설치하세요.')
    for label,cmd,var in (('대화 실행기','llama-server','MOMO_LLAMA'),
                          ('음성 실행기','whisper-cli','MOMO_WHISPER'),
                          ('영상 변환','ffmpeg','MOMO_FFMPEG')):
        exe = shutil.which(os.getenv(var,cmd))
        found = exe and Path(exe).is_file()
        note = f'{cmd} 경로 발견' if found else f'{cmd}를 설치하고 {var} 설정을 확인하세요.'
        if cmd == 'ffmpeg':
            note += ' · libx264와 AAC 지원은 별도 확인하세요.'
        add(label,OK if found else WARN,note)
    attempt('로컬 모델',lambda:weights(add,base(),verify))
    attempt('카메라 경로',lambda:camera_nodes(add,camera))
    attempt('센서 모듈',lambda:vision(add))
    return rows


def result(rows,strict):
    return int(any(r['status']==FAIL or (strict and r['status']==WARN) for r in rows))


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, '인수를 확인하세요. 사용법은 preflight.py --help에서 볼 수 있습니다.\n')


def main():
    parser = PrivateParser(description=__doc__)
    parser.add_argument('--camera',help='확인할 /dev/videoN 또는 로컬 장치 링크')
    parser.add_argument('--verify-models',action='store_true',help='기본 모델 전체를 읽어 SHA-256 대조')
    parser.add_argument('--json',action='store_true',help='결과를 JSON으로 출력')
    parser.add_argument('--strict',action='store_true',help='선택 기능의 확인 항목도 종료 코드 1로 처리')
    args = parser.parse_args()
    try:
        rows = diagnose(args.camera,args.verify_models)
    except (OSError, ValueError, RuntimeError, ImportError):
        rows = [dict(name='진단',status=FAIL,note='설치 경로와 권한을 확인한 뒤 다시 실행하세요.')]
    if args.json:
        print(json.dumps(rows,ensure_ascii=False))
    else:
        print('Jetson 사전 점검   /   장치·DB 미개방, 프로그램 실행·파일 수정 없음')
        for r in rows:
            print(f"[{r['status']}] {r['name']}   {r['note']}")
        print('   '.join(f"{s} {sum(r['status']==s for r in rows)}건" for s in (OK,WARN,FAIL)))
        print('용량 기준은 개발용 권장치입니다. 장치 작동과 전기 안전은 별도로 검증하세요.')
    return result(rows,args.strict)


if __name__ == '__main__':
    sys.exit(main())
