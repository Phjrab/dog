"""Bounded, preflighted 50 Hz gestures. Input angles are joint degrees; output is PWM0..3."""
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / 'example.json'
MOVIE = HERE.parents[1] / 'motion' / 'greeting-poses.csv'
HZ = 50
AXES = ('pitch', 'roll', 'yaw', 'tail')
RATIO = (4, 2, 1, 1)
# Soft limits for this supervised prototype, deliberately inside the swept CAD angles.
LIMITS = (4, 4, 7, 6)
SPEED = (20, 16, 25, 40)  # joint deg/s
ACCEL = (130, 120, 175, 420)  # joint deg/s²
ACTIONS = ('center', 'nod', 'tilt', 'turn', 'wag', 'greet')
ZERO = (0.,) * 4


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('중복된 보정 항목')
        result[key] = value
    return result


def calibration(path=EXAMPLE, hardware=False):
    data = json.loads(Path(path).read_text(encoding='utf8'), object_pairs_hook=unique)
    if (not isinstance(data, dict) or set(data) != {'model', 'interlock_tested', 'axes'}
            or data['model'] != 'E1-MG92B' or type(data['interlock_tested']) is not bool
            or not isinstance(data['axes'], dict) or set(data['axes']) != set(AXES)):
        raise ValueError('E1-MG92B 네 축의 보정 파일이 필요합니다.')
    if hardware and not data['interlock_tested']:
        raise ValueError('하드웨어 차단 시험이 확인되지 않았습니다.')
    axes = []
    for name in AXES:
        item = data['axes'][name]
        keys = ('min_us', 'center_us', 'max_us', 'direction')
        if (not isinstance(item, dict) or set(item) != {*keys, 'us_per_motor_deg', 'verified'}
                or type(item['verified']) is not bool or (hardware and not item['verified'])
                or any(type(item[k]) is not int for k in keys)):
            raise ValueError(f'{name} 보정값 또는 실측 확인이 필요합니다.')
        lo, mid, hi, direction = (item[k] for k in keys)
        slope = item['us_per_motor_deg']
        if not (1100 <= lo < mid < hi <= 1900 and 1450 <= mid <= 1550
                and direction in (-1, 1) and type(slope) in (int, float) and 2 <= slope <= 12):
            raise ValueError(f'{name} 펄스 범위나 방향을 확인하세요.')
        axes.append((lo, mid, hi, direction * slope))
    return tuple(axes)


@dataclass(frozen=True)
class Frame:
    degrees: tuple
    pulses: tuple


def frame(axes, pose):
    if len(pose) != 4 or len(axes) != 4:
        raise ValueError('네 축이 필요합니다.')
    pulses = []
    for i, (angle, (lo, mid, hi, slope)) in enumerate(zip(pose, axes)):
        if not math.isfinite(angle) or abs(angle) > LIMITS[i]:
            raise ValueError(f'{AXES[i]} 각도 제한')
        us = round(mid + angle * RATIO[i] * slope)
        if not lo <= us <= hi:
            raise ValueError(f'{AXES[i]} 보정 범위 초과')
        pulses.append(us)
    return Frame(tuple(pose), tuple(pulses))


def single(axis, amplitude, waypoints, duration):
    index = AXES.index(axis)
    for a, b in zip(waypoints, waypoints[1:]):
        n = round(duration * HZ)
        for k in range(n):
            t = k/n
            fraction = t**3 * (10-15*t+6*t*t)
            pose = list(ZERO)
            pose[index] = amplitude * (a + (b-a)*fraction)
            yield tuple(pose)
    yield ZERO


def greeting(path=MOVIE):
    """Resample the original 24 fps joint tracks at quarter amplitude over 10.5 seconds."""
    with Path(path).open(newline='', encoding='utf8') as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 169:
        raise ValueError('인사 키 수가 다릅니다.')
    samples = []
    for i, row in enumerate(rows):
        values = tuple(float(row[k + '_deg']) for k in ('pitch', 'roll', 'yaw', 'wag'))
        if (int(row['frame']) != i+1 or not abs(float(row['time_s'])-i/24) < 1e-5
                or any(not abs(a) <= lim for a, lim in zip(values, (15, 12, 30, 18)))):
            raise ValueError('인사 키 각도 또는 시간 오류')
        samples.append(values)
    if samples[0] != ZERO or samples[-1] != ZERO:
        raise ValueError('인사 동작은 중립에서 시작하고 끝나야 합니다.')
    # Cubic interpolation avoids velocity jumps at the 24 Hz source knots.
    samples = [ZERO] + samples + [ZERO, ZERO]
    steps = round(7 * 1.5 * HZ)
    for k in range(steps+1):
        x = k * 168 / steps
        n = int(x)
        t = x-n
        yield tuple((2*b + (c-a)*t + (2*a-5*b+4*c-d)*t*t +
                     (-a+3*b-3*c+d)*t**3) / 8 for a,b,c,d in zip(*samples[n:n+4]))


def plan(axes, action):
    if action == 'greet':
        poses = greeting()
    elif action == 'center':
        poses = [ZERO] * HZ
    else:
        axis, amp, knots, sec = {
            'nod': ('pitch', 2.5, (0, -1, 0), .6),
            'tilt': ('roll', 3, (0, 1, 0), .75),
            'turn': ('yaw', 5, (0, 1, 0, -1, 0), .65),
            'wag': ('tail', 5, (0, 1, -1, 1, -1, 0), .54)
        }[action]
        poses = single(axis, amp, knots, sec)
    return preflight(axes, action, poses)


def preflight(axes, action, poses):
    # Brief neutral lead-in and dwell. Never stretch or clip just one joint.
    sequence = [frame(axes, p) for p in [ZERO]*12 + list(poses) + [ZERO]*15]
    previous = sequence[0]
    velocity = ZERO
    for current in sequence:
        change = tuple((a-b)*HZ for a,b in zip(current.degrees, previous.degrees))
        for i, speed in enumerate(change):
            if (abs(speed) > SPEED[i] or abs(speed - velocity[i])*HZ > ACCEL[i]
                    or abs(current.pulses[i]-previous.pulses[i]) > 12):
                raise ValueError(f'{action} 동작이 {AXES[i]} 변화 제한을 넘습니다.')
        previous, velocity = current, change
    return tuple(sequence)


def library(axes):
    return {action:plan(axes, action) for action in ACTIONS}


def reaction(axes, action, pitch=0., yaw=0.):
    """Two bounded sensor gestures. These names are deliberately absent from ACTIONS."""
    if action == 'look' and abs(pitch) <= 2 and abs(yaw) <= 4:
        target = (pitch, 0., yaw, 0.)
        steps = [(target, .56), (target, .36), (ZERO, .56)]
    elif action == 'pet' and pitch == yaw == 0:
        # No nod toward the hand. Small roll and two tail reversals once released.
        steps = [((0., 1.2, 0., 3.), .54), ((0., 1.2, 0., -3.), .52),
                 ((0., .6, 0., 3.), .52), (ZERO, .52)]
    else:
        raise ValueError('허용되지 않은 센서 동작 또는 범위입니다.')
    previous = ZERO
    poses = []
    for target, seconds in steps:
        n = round(seconds * HZ)
        for k in range(n):
            t = k / n
            fraction = t**3 * (10 - 15*t + 6*t*t)
            poses.append(tuple(a + (b-a)*fraction for a,b in zip(previous, target)))
        previous = target
    return preflight(axes, action, poses + [ZERO])
