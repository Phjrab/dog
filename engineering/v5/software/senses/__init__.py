"""In-process sensor state. Only local workers can deliver a physical event."""
from drive.control import Refused
from drive.planner import calibration, reaction
from .filters import Contact, Gaze, profile, target, valid_point

EVENTS = ('look', 'pet')
MAX_AGE = {'look': .38, 'pet': .12}


def offline():
    return dict(mode='offline', camera='off', gpio='off', face=None, touch='', reaction='',
                ready={'look':False, 'pet':False}, expires_in=0, outcome='')


class Senses:
    """All mutations share the motor controller lock. Never do I/O while holding it."""
    def __init__(self, control, axes=None, config=None, camera=False, gpio=False):
        self.c = control
        self.axes = axes if axes is not None or control.link.hardware else calibration()
        self.config = profile() if config is None else config
        self.live = {'look':bool(camera), 'pet':bool(gpio)}
        self.fault = set()
        self.last = {k:-float('inf') for k in EVENTS}
        self.since = -float('inf')
        self.gaze, self.contact = Gaze(), Contact()
        self.event, self.result, self.touch = '', '', ''
        self.touch_until = self.event_until = 0.
        if self.axes is not None:
            reaction(self.axes, 'pet')
            for p in (-2, 2):
                for y in (-4, 4):
                    reaction(self.axes, 'look', p, y)

    def _fresh(self, name):
        return (self.live[name] and name not in self.fault and
                0 <= self.c.clock() - self.last[name] <= MAX_AGE[name])

    def physical_ready(self, name):
        key = 'camera_verified' if name == 'look' else 'touch_verified'
        if name == 'look' and self.live['pet'] and not self.hand_clear():
            return False
        return self.axes is not None and self.config[key] and self._fresh(name)

    def hand_clear(self):
        return (self._fresh('pet') and self.contact.ready and self.contact.level is False and
                self.c.clock() - self.contact.since >= .20)

    def authorize(self, name):
        if not self.physical_ready(name) or (name == 'pet' and not self.hand_clear()):
            raise Refused('센서 실측, 입력 상태와 터치 해제를 확인하세요.')
        self.since = self.c.clock()
        if name == 'look':
            self.gaze = Gaze()  # Do not replay detections from before the permit.

    def discard_pending(self):
        # After quiet hours, require a new press and a new run of gaze samples.
        self.since = self.c.clock()
        # An active gaze's safety guard must still see the current target.
        if self.c.action != 'look' or self.c.phase not in ('starting', 'playing'):
            self.gaze = Gaze()

    def _state(self, name):
        if not self.live[name]:
            return 'demo' if name == 'look' and not self.c.link.hardware else 'off'
        return 'live' if self._fresh(name) else 'error'

    def status(self):
        with self.c.lock:
            base = self.c.status()
            now = self.c.clock()
            state = self._state('look')
            point = self.gaze.point
            if state == 'error' or now-self.gaze.stamp >= 3.:
                self.gaze = Gaze()
                point = None
            face = dict(x=round(point[0],3), y=round(point[1],3)) if point else None
            shown = now < self.event_until
            ready = {k:not base['quiet'] and (base['manual'] if not self.c.link.hardware else
                        self.c.permit == k and self.physical_ready(k)) for k in EVENTS}
            return dict(mode=base['mode'], quiet=base['quiet'], camera=state, gpio=self._state('pet'), face=face,
                        touch=self.touch if now < self.touch_until else '',
                        reaction=self.event if shown else '', outcome=self.result if shown else '',
                        ready=ready, expires_in=base['expires_in'] if self.c.permit in EVENTS else 0)

    def demo(self, name, x=None, y=None):
        with self.c.lock:
            if name == 'look':
                if self._state(name) != 'demo' or not valid_point(x,y):
                    raise Refused('모의 시선은 시뮬레이션에서 0~1 좌표로만 입력하세요.')
                self.gaze = Gaze()
                self.gaze.update((x,y), self.c.clock())
            elif name != 'pet':
                raise Refused('알 수 없는 감각입니다.')
            self._respond(name, False)
            return self.status()

    def _respond(self, name, physical):
        now = self.c.clock()
        self.event, self.event_until, self.result = name, now+4., 'preview'
        if name == 'pet':
            self.touch, self.touch_until = 'gpio' if physical else 'web', now+4.
        if self.c.link.hardware and not physical:
            return  # Virtual touches are feedback-only, even with a physical permit.
        state = self.c.status()
        if self.c.link.hardware:
            if self.c.permit != name or not self.physical_ready(name):
                self.result = 'blocked'
                return
        elif not state['manual']:
            self.result = 'blocked'
            return
        point = self.gaze.point if name == 'look' else None
        pitch, yaw = target(self.config, *point) if point else (0., 0.)
        if point and max(abs(pitch),abs(yaw)) < .2:
            if self.c.link.hardware:
                self.c._reset_permit()
            return

        def guard():
            # Queried in the writer before arm and at every tick. No camera operations here.
            with self.c.lock:
                if not self._fresh(name):
                    return False
                if point:
                    if self.live['pet'] and not self.hand_clear():
                        return False
                    return self.gaze.point is not None and all(
                        abs(a-b) <= .18 for a,b in zip(self.gaze.point, point))
                return self.contact.level is False
        try:
            frames = reaction(self.axes, name, pitch, yaw)
            self.c._begin(name, frames, guard if physical else None)
            self.result = 'started'
        except (Refused, ValueError):
            if self.c.link.hardware:
                self.c._reset_permit()
            self.result = 'blocked'

    def sample(self, name, value, stamp):
        """Local camera/GPIO worker only. Reject stale or misordered samples."""
        with self.c.lock:
            if not self.live[name] or name in self.fault or self.c.closing:
                return
            if (not 0 <= self.c.clock() - stamp <= MAX_AGE[name] or stamp <= self.last[name]
                    or (name == 'pet' and type(value) is not bool)
                    or (name == 'look' and value is not None and not valid_point(*value))):
                self.failed(name)
                return
            if (self.last[name] != -float('inf') and stamp-self.last[name] > MAX_AGE[name]):
                self.failed(name)
                return
            self.last[name] = stamp
            if name == 'look':
                if stamp < self.since:
                    return
                point = self.gaze.update(value, stamp)
                if point:
                    self._respond(name, True)
            else:
                pressed = self.contact.update(value, stamp)
                if pressed is not None and pressed >= self.since:
                    self._respond(name, True)

    def failed(self, name):
        with self.c.lock:
            self.fault.add(name)
            if name == 'look':
                self.gaze = Gaze()
            if self.c.permit == name or (self.c.action == name and self.c.phase in ('starting','playing')):
                self.c.stop()
