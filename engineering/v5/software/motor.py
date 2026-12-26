"""Jetson E1 drive CLI. Default 'serve' simulates without probing any serial device."""
import argparse
import csv
import json
import os
from pathlib import Path
import signal
import sys
import threading

from drive.control import Controller, Refused
from drive.ipc import Service, call, claim
from drive.link import LinkFault, SerialLink, Simulation
from drive.planner import ACTIONS, AXES, EXAMPLE, HZ, calibration, library
from senses.devices import PIN, device_name, workers
from senses.filters import profile
from store import init


def serve(db, plans, port, axes=None, config=None, camera=None, touch_pin=None):
    done = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: done.set())
    with claim(db):
        control = Controller(SerialLink(port) if port else Simulation(), plans, axes=axes,
                             config=config, camera=bool(camera), gpio=bool(touch_pin))
        try:
            if camera or touch_pin:
                print('선택한 센서 입력 사용 · 영상 저장 없음', flush=True)
            with Service(db, control) as server, workers(control.senses, camera, touch_pin):
                print('USB 연결 · 출력 차단 · 일회 허용 대기' if port else
                      '시뮬레이션 · 서보 출력 없음', flush=True)
                server.run(done)
        finally:
            control.close()


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='cmd', required=True)
    launch = sub.add_parser('serve', help='Run the single motor service. Default simulation.')
    launch.add_argument('--port', help='USB device, e.g. /dev/serial/by-id/...')
    launch.add_argument('--calibration', type=Path, help='Measured values. Required with --port.')
    launch.add_argument('--camera', type=device_name, help='Local UVC /dev/videoN only')
    launch.add_argument('--touch-pin', type=int, choices=(PIN,), help='Jetson physical BOARD pin')
    check = sub.add_parser('check', help='Preflight with no serial access.')
    check.add_argument('--calibration', type=Path)
    check.add_argument('--csv', type=Path, help='Export all neutral-to-neutral trajectories')
    for parser in (check, launch):
        parser.add_argument('--sensor-calibration', type=Path)
    sub.add_parser('senses')
    sub.add_parser('touch', help='Virtual input. Can never move physical servos.')
    face = sub.add_parser('face', help='Simulated face centre, 0..1')
    face.add_argument('x', type=float)
    face.add_argument('y', type=float)
    allow = sub.add_parser('allow', help='Permit once from the local Jetson account.')
    allow.add_argument('source', choices=('dashboard','arrival','look','pet'))
    allow.add_argument('--seconds', type=int)
    play = sub.add_parser('play')
    play.add_argument('action', choices=ACTIONS)
    sub.add_parser('stop')
    sub.add_parser('status')
    args = cli.parse_args()
    os.umask(0o077)
    if args.cmd in ('check', 'serve'):
        if args.cmd == 'serve' and bool(args.port) != bool(args.calibration):
            cli.error('--port and --calibration must be supplied together for USB mode')
        axes = calibration(args.calibration or EXAMPLE, hardware=bool(args.calibration))
        plans = library(axes)
        config = profile(args.sensor_calibration) if args.sensor_calibration else profile()
        if args.cmd == 'serve':
            if args.port and ((args.camera and not config['camera_verified'])
                              or (args.touch_pin and not config['touch_verified'])):
                cli.error('USB 모드에는 해당 센서 실측과 --sensor-calibration 파일이 필요합니다.')
            serve(init(), plans, args.port, axes, config, args.camera, args.touch_pin)
            return 0
        if args.sensor_calibration:
            from drive.planner import reaction
            for pitch in (-2,2):
                for yaw in (-4,4):
                    reaction(axes, 'look', pitch, yaw)
            reaction(axes, 'pet')
            print('센서 동작 범위 확인 · 카메라 실측', config['camera_verified'],
                  '· 터치 실측', config['touch_verified'])
        for name, seq in plans.items():
            print(name, len(seq), 'frames,', round(len(seq)/HZ, 2), 's')
        if args.csv:
            with args.csv.open('x', newline='', encoding='utf8') as f:
                writer = csv.writer(f)
                writer.writerow(['action','time_s',*[n+'_deg' for n in AXES],
                                 *[f'pwm{i}_us' for i in range(4)]])
                for name, seq in plans.items():
                    for i, frame in enumerate(seq):
                        writer.writerow([name, i/HZ, *[round(x, 6) for x in frame.degrees], *frame.pulses])
        return 0
    db = init()
    if args.cmd == 'allow':
        default = 5 if args.source in ('look','pet') else 30
        state = call(db, 'allow', source=args.source,
                     seconds=default if args.seconds is None else args.seconds)
    elif args.cmd == 'face':
        state = call(db, 'face', x=args.x, y=args.y)
    elif args.cmd == 'play':
        state = call(db, 'play', action=args.action, ticket=call(db)['ticket'])
    else:
        state = call(db, args.cmd)
    state.pop('ticket', None)
    print(json.dumps(state, ensure_ascii=False, indent=2))
    return 1 if state.get('phase',state.get('mode')) in ('offline','fault') else 0


if __name__ == '__main__':
    try:
        sys.exit(run())
    except (ValueError, OSError, Refused, LinkFault) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
