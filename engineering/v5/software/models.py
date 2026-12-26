"""Download only on explicit install. Ordinary operation uses a private Unix-domain socket."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import socket
import tempfile
import urllib.request

from store import init

BASE = Path(os.getenv('MOMO_MODELS', '~/.local/share/momo-models')).expanduser()
FILES = {
    'chat': ('ggml-org/Qwen3-1.7B-GGUF','daeb8e2d528a760970442092f6bf1e55c3b659eb',
             'Qwen3-1.7B-Q4_K_M.gguf','d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5'),
    'speech': ('ggerganov/whisper.cpp','5359861c739e955e79d9a303bcbc70fb988958b1',
               'ggml-base.bin','60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe')
}


def valid(file,key):
    sha=hashlib.sha256()
    if not file.is_file():
        return False
    with file.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            sha.update(block)
    return sha.hexdigest()==key


def install(kind):
    repo,ref,name,key=FILES[kind]
    BASE.mkdir(mode=0o700,parents=True,exist_ok=True)
    dest=BASE/name
    if dest.exists():
        if valid(dest,key):
            return print('설치됨',name)
        raise SystemExit(f'파일 검증 실패. 기존 파일을 확인하세요. {dest}')
    print('모델 다운로드',name,flush=True)
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        local=Path(tmp)/name
        with urllib.request.urlopen(f'https://huggingface.co/{repo}/resolve/{ref}/{name}',timeout=180) as res:
            with local.open('xb') as f:
                shutil.copyfileobj(res,f,1024*1024)
        if not valid(local,key):
            raise SystemExit('모델 검증 실패')
        os.link(local,dest)
    print('검증 완료',dest)


def serve(cpu):
    exe=shutil.which(os.getenv('MOMO_LLAMA','llama-server'))
    if not exe:
        raise SystemExit('llama-server를 설치하고 MOMO_LLAMA에 경로를 지정하세요.')
    _,_,name,key=FILES['chat']
    model=BASE/name
    if not valid(model,key):
        raise SystemExit('Qwen3 가중치가 없습니다. 먼저 models.py install chat 을 실행하세요.')
    sock=init().with_name('momo-llm.sock')
    if len(os.fsencode(sock))>102:
        raise SystemExit('MALTESE_HOME 경로를 짧게 설정하세요.')
    if sock.is_socket() and not sock.is_symlink():
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as test:
            test.settimeout(2)
            try:
                test.connect(str(sock))
            except ConnectionRefusedError:
                sock.unlink()
            else:
                raise SystemExit('이미 실행 중입니다.')
    if sock.exists() or sock.is_symlink():
        raise SystemExit('소켓 위치에 다른 파일이 있습니다.')
    args=[exe,'-m',str(model.resolve()),'--alias','momo-qwen','--host',str(sock),
          '--offline','--no-webui','--log-disable','--reasoning','off','--jinja',
          '--chat-template-kwargs','{"enable_thinking":false}','-c','2048',
          '-t','4','-np','1','-b','256','-ngl','0' if cpu else '99']
    print('Qwen3 로컬 대화 시작 · 개인 소켓 전용 · 종료 Ctrl+C',flush=True)
    env={k:v for k,v in os.environ.items() if k in
         ('HOME','PATH','LANG','LD_LIBRARY_PATH','CUDA_VISIBLE_DEVICES','TMPDIR')}
    os.execve(exe,args,env)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='task',required=True)
    sub.add_parser('install').add_argument('model',choices=FILES)
    sub.add_parser('serve').add_argument('--cpu',action='store_true')
    sub.add_parser('check')
    args=parser.parse_args()
    if args.task=='install':
        install(args.model)
    elif args.task=='serve':
        serve(args.cpu)
    else:
        for kind,(_,_,name,key) in FILES.items():
            print(name,'OK' if valid(BASE/name,key) else '설치 또는 확인 필요')
        for env,cmd in [('MOMO_LLAMA','llama-server'),('MOMO_WHISPER','whisper-cli'),('MOMO_FFMPEG','ffmpeg')]:
            print(cmd,shutil.which(os.environ.get(env,cmd)) or '설치 필요')
