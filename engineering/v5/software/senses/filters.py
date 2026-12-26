"""Pure transforms. The only camera data retained here are short-lived 2-D centres."""
import json
from pathlib import Path

from drive.planner import unique

EXAMPLE = Path(__file__).with_name('example.json')


def profile(path=EXAMPLE):
    p = json.loads(Path(path).read_text(encoding='utf8'), object_pairs_hook=unique)
    if (type(p) is not dict or set(p) != {'model', 'camera_verified', 'touch_verified',
            'cx', 'cy', 'yaw_sign', 'pitch_sign', 'yaw_gain', 'pitch_gain'}
            or p['model'] != 'R2-B0520-TTP223'
            or any(type(p[k]) is not bool for k in ('camera_verified', 'touch_verified'))
            or any(type(p[k]) is not int or p[k] not in (-1, 1) for k in ('yaw_sign', 'pitch_sign'))
            or any(type(p[k]) not in (float,int) or not a <= p[k] <= b for k,a,b in (
                ('cx', .35, .65), ('cy', .35, .65), ('yaw_gain', 2, 16), ('pitch_gain', 1, 10)))):
        raise ValueError('R2 시선·터치 보정을 확인하세요.')
    return p


def valid_point(x, y):
    return all(type(a) in (float, int) and 0 <= a <= 1 for a in (x, y))


def target(p, x, y):
    if not valid_point(x, y):
        raise ValueError('얼굴 중심 좌표가 잘못되었습니다.')

    def axis(name, error, limit):
        e = max(0., abs(error) - .04)
        return p[name+'_sign'] * (1 if error >= 0 else -1) * min(limit, p[name+'_gain']*e)
    return axis('pitch', p['cy'] - y, 2.), axis('yaw', x - p['cx'], 4.)


class Gaze:
    """One steady, unambiguous target. First three samples per acquisition only."""
    def __init__(self):
        self.point = None
        self.stamp = -float('inf')
        self.hits = 0

    def update(self, point, stamp):
        if point is None:
            self.hits, self.point = 0, None
        elif self.point is None or not 0 < stamp-self.stamp <= .32 or any(
                abs(a-b) > .10 for a,b in zip(point, self.point)):
            self.hits, self.point = 1, point
        else:
            self.point = tuple(.55*a + .45*b for a,b in zip(point, self.point))
            self.hits += 1
        self.stamp = stamp
        return self.point if self.hits == 3 else None


class Contact:
    """Require clean LOW after startup. Emit once only after a deliberate tap ends."""
    def __init__(self):
        self.level, self.ready, self.pressed = None, False, False
        self.since = self.start = 0.

    def update(self, high, now):
        if high != self.level:
            self.since, self.level = now, high
        held = now - self.since
        if high:
            if self.ready and held >= .08:
                self.start, self.pressed, self.ready = self.since, True, False
            if self.pressed and now - self.start > 2:
                self.pressed = False
        elif held >= .20:
            trigger = self.pressed and .08 <= self.since-self.start <= 2.
            self.ready, self.pressed = True, False
            if trigger:
                return self.start
        return None
