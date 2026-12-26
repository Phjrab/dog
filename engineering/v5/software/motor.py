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
from store import init


def serve(db, plans, port):
    done = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: done.set())
    with claim(db):
        control = Controller(SerialLink(port) if port else Simulation(), plans)
        try:
            with Service(db, control) as server:
                print('USB 연결 · 출력 차단 · 일회 허용 대기' if port else
                      '시뮬레이션 · 하드웨어 연결 없음', flush=True)
                server.run(done)
        finally:
            control.close()


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='cmd', required=True)
    launch = sub.add_parser('serve', help='Run the single motor service. Default simulation.')
    launch.add_argument('--port', help='USB device, e.g. /dev/serial/by-id/...')
    launch.add_argument('--calibration', type=Path, help='Measured values. Required with --port.')
    check = sub.add_parser('check', help='Preflight with no serial access.')
    check.add_argument('--calibration', type=Path)
    check.add_argument('--csv', type=Path, help='Export all neutral-to-neutral trajectories')
    allow = sub.add_parser('allow', help='Permit once from the local Jetson account.')
    allow.add_argument('source', choices=('dashboard','arrival'))
    allow.add_argument('--seconds', type=int, default=30)
    play = sub.add_parser('play')
    play.add_argument('action', choices=ACTIONS)
    sub.add_parser('stop')
    sub.add_parser('status')
    args = cli.parse_args()
    os.umask(0o077)
    if args.cmd in ('check', 'serve'):
        if args.cmd == 'serve' and bool(args.port) != bool(args.calibration):
            cli.error('--port and --calibration must be supplied together for USB mode')
        plans = library(calibration(args.calibration or EXAMPLE, hardware=bool(args.calibration)))
        if args.cmd == 'serve':
            serve(init(), plans, args.port)
            return 0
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
        state = call(db, 'allow', source=args.source, seconds=args.seconds)
    elif args.cmd == 'play':
        state = call(db, 'play', action=args.action, ticket=call(db)['ticket'])
    else:
        state = call(db, args.cmd)
    state.pop('ticket', None)
    print(json.dumps(state, ensure_ascii=False, indent=2))
    return 1 if state['phase'] in ('offline','fault') else 0


if __name__ == '__main__':
    try:
        sys.exit(run())
    except (ValueError, OSError, Refused, LinkFault) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
