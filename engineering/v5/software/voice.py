"""Supervised local Jetson console. Press Enter to record. No background listening."""
import argparse
import os
import shutil
import sqlite3
import subprocess
from werkzeug.exceptions import HTTPException

from local_ai import speech_config, talk, transcribe
from routines import is_quiet
from store import connect, init


def record(device,seconds):
    return subprocess.run(['arecord','-q','-D',device,'-t','raw','-f','S16_LE','-c','1','-r',
                           '16000','-d',str(seconds)],timeout=seconds+5,
                          stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,check=True).stdout


def speak(reply):
    # Pass even user-controlled excerpts as stdin, never as process options.
    subprocess.run(['espeak-ng','-v','ko','-s','145','--stdin'],input=reply.encode('utf8'),
                   check=True,timeout=65)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--device',default='default')
    p.add_argument('--seconds',type=int,choices=range(1,16),default=6)
    p.add_argument('--no-memory',action='store_true')
    p.add_argument('--speak',action='store_true',help='Use the local default speaker with espeak-ng.')
    args=p.parse_args()
    os.umask(0o077)
    db=init()
    recent=0
    history=[]
    config=speech_config()
    if args.speak and not shutil.which('espeak-ng'):
        raise SystemExit('espeak-ng 설치 및 한국어 음성을 확인하세요.')
    print('문장을 입력하거나 빈 줄에서 Enter를 누르면 녹음합니다. /clear 대화 초기화, /quit 종료')
    while True:
        try:
            prompt=input('> ').strip()
            if prompt=='/quit':
                break
            if prompt=='/clear':
                history=[]
                recent=0
                continue
            if not prompt:
                if not config or not shutil.which('arecord'):
                    print('Whisper와 arecord를 설치해야 음성을 사용할 수 있어요.')
                    continue
                print(f'{args.seconds}초만 녹음합니다.',flush=True)
                prompt=transcribe(config,record(args.device,args.seconds),db.parent)
                if not prompt:
                    print('다시 말해 주세요.')
                    continue
                print('나 ·',prompt)
            if len(prompt)>300:
                print('한 번에 300자까지 입력하세요.')
                continue
            result=talk(db,prompt,history,recent=recent,remember=not args.no_memory)
            reply=result['reply']
            recent=result['id']
            history=[] if recent or result['engine']=='search' else (history+[[prompt,reply]])[-2:]
            print(result['engine'],'·',reply)
            if args.speak:
                # Recheck after inference, then close the transaction before starting speech.
                with connect(db) as conn:
                    quiet = is_quiet(conn)
                if not quiet:
                    speak(reply)
        except sqlite3.Error:
            print('저장소 연결을 확인하세요. 대답은 소리 내 읽지 않았어요.')
        except (HTTPException,subprocess.SubprocessError,OSError):
            print('장치·음성 엔진과 현재 처리 중인 요청을 확인하세요.')
        except (EOFError,KeyboardInterrupt):
            break


if __name__=='__main__':
    main()
