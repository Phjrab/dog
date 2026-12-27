"""Measure the unmodified 50 Hz control loop, with and without local UI reads."""
import argparse
import json
import math
import os
from pathlib import Path
import platform
from statistics import mean
import tempfile
import threading
import time

from drive import ipc
from drive.control import Controller
from drive.link import Simulation
from drive.planner import HZ, calibration, plan
from store import init

# Active page polling periods in mirror.js, app.js and home.js.
POLL_SECONDS = {'motion': .073, 'status': .18, 'senses': .85}
PERIOD_MS = 1000 / HZ


def read(path):
    try:
        return path.read_text().strip('\x00\n ')
    except (OSError, UnicodeError):
        return ''


def cpu_counters(root=Path('/')):
    # Guest counters are already included in user and nice.
    fields = read(root / 'proc/stat').split('\n', 1)[0].split()
    if len(fields) < 6 or fields[0] != 'cpu':
        return None
    try:
        ticks = list(map(int, fields[1:9]))
        return sum(ticks), ticks[3] + ticks[4]
    except ValueError:
        return None


def busy(before, after):
    if not before or not after:
        return None
    total, idle = (a-b for a, b in zip(after, before))
    if total > 0 and 0 <= idle <= total:
        return round(100*(total-idle)/total, 2)
    return None


def sensors(root=Path('/')):
    available = None
    for line in read(root / 'proc/meminfo').splitlines():
        words = line.split()
        if len(words) == 3 and words[0] == 'MemAvailable:' and words[1].isdigit() and words[2] == 'kB':
            available = round(int(words[1])/1024, 1)
    temperatures = {}
    for zone in sorted((root / 'sys/class/thermal').glob('thermal_zone*')):
        name = read(zone / 'type')
        try:
            degrees = int(read(zone / 'temp'))/1000
        except ValueError:
            continue
        if name and -40 <= degrees <= 160:
            temperatures[name] = max(temperatures.get(name, degrees), degrees)
    return dict(available_mib=available, temperature_c=temperatures)


def distribution(values):
    if not values:
        return None
    ordered = sorted(values)
    return dict(mean=round(mean(ordered), 3), p95=round(ordered[math.ceil(.95*len(ordered))-1], 3),
                maximum=round(ordered[-1], 3))


def timing(stamps):
    periods = [(b-a)*1000 for a,b in zip(stamps, stamps[1:])]
    return dict(ack_frames=len(stamps), interval_ms=distribution(periods),
                abs_jitter_ms=distribution([abs(v-PERIOD_MS) for v in periods]),
                intervals_over_25ms=sum(v > 25 for v in periods))


class ClockedSimulation(Simulation):
    def __init__(self):
        super().__init__()
        self.stamps = []

    def send(self, kind, pulses=()):
        super().send(kind, pulses)
        if kind == 'P':
            self.stamps.append(time.monotonic())


def exercise(db, control, action, polling):
    start_sensors = sensors()
    latencies = {key: [] for key in POLL_SECONDS}
    unavailable = stale = 0
    status = control.status()
    if status['mode'] != 'simulation':
        raise RuntimeError('가상 제어기만 시험할 수 있습니다.')
    target = len(control.plans[action])
    cpu0 = cpu_counters()
    process0 = time.process_time()
    start = time.monotonic()
    due = {key:start for key in POLL_SECONDS}
    control.start(action, status['ticket'])
    deadline = start + 2*target/HZ + 1
    while control.worker.is_alive() and time.monotonic() < deadline:
        if polling:
            for key, period in POLL_SECONDS.items():
                stamp = time.monotonic()
                if stamp < due[key] or not control.worker.is_alive():
                    continue
                packet = ipc.call(db, key)
                latencies[key].append(1000*(time.monotonic()-stamp))
                due[key] = stamp + period
                if packet.get('mode') != 'simulation':
                    unavailable += 1
                elif key == 'motion' and packet.get('stale'):
                    stale += 1
        wake = min(due.values()) if polling else deadline
        control.worker.join(timeout=max(0, min(wake,deadline)-time.monotonic()))
    timeout = control.worker.is_alive()
    if timeout:
        control.stop()
        control.worker.join()
    elapsed = time.monotonic()-start
    cpu = time.process_time()-process0
    system_cpu = busy(cpu0, cpu_counters())
    final = control.status()
    summary = timing(control.link.stamps)
    complete = (final['result'] == 'done' and not timeout and
                final['done'] == target == summary['ack_frames'])
    return dict(**summary, elapsed_ms=round(elapsed*1000, 2),
                one_core_cpu_pct=round(100*cpu/elapsed, 2), system_cpu_pct=system_cpu,
                sensors_before=start_sensors, sensors_after=sensors(), complete=complete,
                fault='timeout' if timeout else final['error'],
                polls={k:dict(count=len(v), roundtrip_ms=distribution(v)) for k,v in latencies.items()},
                unavailable=unavailable, stale_motion=stale)


def trial(action, frames, polling):
    # Dedicated directory, UI reads only. No real user database or service socket.
    with tempfile.TemporaryDirectory(prefix='momo-j-') as home:
        db = init(home)
        control = Controller(ClockedSimulation(), {action:frames})
        try:
            with ipc.Service(db, control) as service:
                done = threading.Event()
                thread = threading.Thread(target=service.run, args=(done,))
                thread.start()
                try:
                    return exercise(db, control, action, polling)
                finally:
                    done.set()
                    thread.join()
        finally:
            control.close()


def run(quick):
    action = 'nod' if quick else 'greet'
    frames = plan(calibration(), action)
    baseline = trial(action, frames, False)
    polled = trial(action, frames, True)
    return dict(mode='simulation', action=action, frames=len(frames), target_hz=HZ,
                cpu_count=len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else os.cpu_count(),
                platform=platform.system(), arch=platform.machine(), python=platform.python_version(),
                model=read(Path('/proc/device-tree/model')) or None,
                poll_ms={k:round(v*1000) for k,v in POLL_SECONDS.items()},
                baseline=baseline, polled=polled,
                ok=baseline['complete'] and polled['complete'] and
                not polled['unavailable'] and not polled['stale_motion'] and
                all(p['count'] for p in polled['polls'].values()))


def show(result):
    print(result['model'] or result['arch'], '· 가상 제어기', result['action'], '· 목표', HZ, 'Hz')
    for key, label in [('baseline','화면 조회 전'), ('polled','화면 조회 중')]:
        r = result[key]
        print(label, '·', r['ack_frames'], '/', result['frames'], '프레임',
              '· 프로세스 CPU', r['one_core_cpu_pct'], '%')
        if r['interval_ms']:
            print('  평균 간격', r['interval_ms']['mean'], 'ms · 절대 편차 95백분위',
                  r['abs_jitter_ms']['p95'], 'ms · 25ms 초과', r['intervals_over_25ms'], '회')
        if r['fault']:
            print('  중단 사유', r['fault'])
        sensor = r['sensors_after']
        if sensor['available_mib'] is not None:
            print('  사용 가능 메모리', sensor['available_mib'], 'MiB')
        for name, temp in sensor['temperature_c'].items():
            print(' ', name, temp, '°C')
    r = result['polled']
    for key, p in r['polls'].items():
        if p['count']:
            print(key, p['count'], '회 · 로컬 왕복 95백분위', p['roundtrip_ms']['p95'], 'ms')
    print('응답 누락', r['unavailable'], '회 · 오래된 동작 정보', r['stale_motion'], '회')
    print('시험 완료' if result['ok'] else '수집 결과 확인 필요')


def main():
    parser = argparse.ArgumentParser(description='모모 전용 임시 환경에서 가상 제어기를 비교합니다.')
    parser.add_argument('--quick', action='store_true', help='짧은 끄덕임으로 시험')
    parser.add_argument('--json', action='store_true', help='결과를 JSON으로 출력')
    args = parser.parse_args()
    result = run(args.quick)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        show(result)
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
