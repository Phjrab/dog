"""Exactly one serial writer. A hardware permit authorizes one gesture, never a queue."""
import math
import secrets
import threading
import time

from .link import LinkFault
from .planner import HZ

POSE_HISTORY = 12
POSE_MAX_AGE = .150


class Refused(ValueError):
    pass


class Controller:
    def __init__(self, link, plans, clock=time.monotonic, **sensor_options):
        self.link, self.plans, self.clock = link, plans, clock
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.worker = None
        self.phase = 'starting'
        self.error = self.action = self.result = ''
        self.done = self.total = 0
        self.last = None
        self.permit = ''
        self.expires = self.until = self.issued_wall = 0.
        self.ticket = ''
        self.closing = False
        self.quiet = False
        try:
            link.send('D')
            from senses import Senses
            self.senses = Senses(self, **sensor_options)
        except Exception:
            link.close()
            raise
        self.phase = 'idle'
        self._reset_permit()
        self._run = ''
        self._publish_motion()

    def _publish_motion(self, delivered=None):
        """Replace an immutable snapshot under the existing writer lock. No I/O or listeners."""
        if self.phase == 'playing' and delivered is not None:
            stamp = delivered[0]
            self._poses = (self._poses + (delivered,))[-POSE_HISTORY:]
        else:
            stamp = self.clock()
            self._poses = ()
        self._motion = (self.phase, self.result, self.action, self._run, self.done,
                        self.total, stamp, self._poses)

    def motion(self):
        """A reader never takes the control lock, resets permissions or touches serial."""
        phase, result, action, run, done, frames, stamp, poses = self._motion
        now = self.clock()
        stale = phase == 'fault' or (phase != 'idle' and not 0 <= now-stamp <= POSE_MAX_AGE)
        samples = [] if stale else [[round(t*1000, 3), *(round(a, 4) for a in angles)]
                                    for t, angles in poses]
        return dict(mode='usb' if self.link.hardware else 'simulation', phase=phase,
                    result=result, action=action, run=run, done=done, frames=frames,
                    now_ms=round(now*1000, 3), stale=stale, samples=samples)

    def _reset_permit(self):
        self.permit = '' if self.link.hardware else 'simulation'
        self.expires = 0.
        self.ticket = secrets.token_hex(12)

    def set_quiet(self, active):
        """Block new automatic starts. Never interrupt a gesture or revoke a manual ticket."""
        with self.lock:
            if self.quiet == active:
                return
            self.quiet = active
            if active and self.permit in ('arrival', 'look', 'pet'):
                self._reset_permit()
            if not active:
                self.senses.discard_pending()

    def status(self):
        with self.lock:
            now = self.clock()
            if self.link.hardware and self.permit and (now >= self.expires or
                    (self.permit in ('look', 'pet') and not self.senses.physical_ready(self.permit))):
                self._reset_permit()
            ready = self.phase == 'idle' and now >= self.until and not self.closing
            manual = ready and self.permit in ('dashboard', 'simulation')
            arrival = ready and not self.quiet and self.permit in ('arrival', 'simulation')
            return dict(mode='usb' if self.link.hardware else 'simulation', phase=self.phase,
                        action=self.action, result=self.result, error=self.error,
                        quiet=self.quiet, manual=manual, arrival=arrival, ticket=self.ticket if manual else '',
                        expires_in=max(0, math.ceil(self.expires-now)) if self.permit else 0,
                        cooldown=max(0, math.ceil(self.until-now)),
                        done=self.done, frames=self.total,
                        joint_deg=[round(x, 2) for x in self.last.degrees] if self.last else [],
                        pwm_us=list(self.last.pulses) if self.last else [])

    def allow(self, source, seconds):
        with self.lock:
            if not self.link.hardware:
                raise Refused('시뮬레이션은 별도 허용 없이 실행할 수 있어요.')
            if (source not in ('dashboard','arrival','look','pet') or type(seconds) is not int
                    or not 1 <= seconds <= {'dashboard':30,'arrival':3600,'look':10,'pet':10}[source]):
                raise Refused('허용 대상과 시간을 확인하세요.')
            if self.closing or self.phase != 'idle' or self.clock() < self.until:
                raise Refused('정지 상태와 동작 간 대기 시간을 확인하세요.')
            if self.quiet and source != 'dashboard':
                raise Refused('조용한 시간에는 자동 동작을 허용할 수 없어요.')
            if source in ('look','pet'):
                self.senses.authorize(source)
            self.permit = source
            self.ticket = secrets.token_hex(12)
            self.expires = self.clock() + seconds
            self.issued_wall = time.time()
            self.result = ''
            self._publish_motion()
            return self.status()

    def start(self, action, ticket=None, arrival_at=None):
        with self.lock:
            state = self.status()
            if action not in self.plans:
                raise Refused('등록되지 않은 동작입니다.')
            if arrival_at is None:
                if not (state['manual'] and type(ticket) is str and ticket == self.ticket):
                    raise Refused('먼저 허용 상태를 확인하고 다시 시도하세요.')
            elif (not state['arrival'] or action != 'greet' or arrival_at < self.issued_wall
                  or not 0 <= time.time() - arrival_at <= 3):
                raise Refused('귀가 허용 시간이 지났습니다.')
            return self._begin(action, self.plans[action])

    def _begin(self, action, frames, guard=None):
        with self.lock:
            if self.closing or self.phase != 'idle' or self.clock() < self.until:
                raise Refused('이 동작을 시작할 수 없습니다.')
            if self.quiet and action in ('look', 'pet'):
                raise Refused('조용한 시간에는 시선과 터치에 반응하지 않아요.')
            if self.link.hardware and action in ('look', 'pet'):
                if (guard is None or self.permit != action or self.clock() >= self.expires
                        or not guard()):
                    raise Refused('센서 허용 또는 입력 유효시간이 지났습니다.')
            self.permit = self.ticket = ''
            self.expires = 0.
            self.action, self.result, self.phase = action, '', 'starting'
            self.done, self.total, self.last = 0, len(frames), None
            self._run = secrets.token_hex(8)  # Correlates polls, independent of the one-use ticket.
            self._publish_motion()
            self.cancel.clear()
            self.worker = threading.Thread(target=self._play, args=(frames, guard),
                                           name='e1-writer', daemon=False)
            self.worker.start()
            return self.status()

    def _play(self, frames, guard):
        def interrupted():
            if guard and not guard():
                self.cancel.set()
            return self.cancel.is_set()

        problem = ''
        try:
            self.link.send('D')
            if interrupted():
                return
            self.link.send('A', frames[0].pulses)
            with self.lock:
                if not self.cancel.is_set():
                    self.phase = 'playing'
                    self._publish_motion()
            period = 1./HZ
            next_tick = self.clock() + period
            for f in frames:
                if self.cancel.wait(max(0., next_tick-self.clock())):
                    break
                now = self.clock()
                if now - next_tick > .060:
                    raise LinkFault('LATE_FRAME')
                if interrupted():
                    break
                self.link.send('P', f.pulses)
                delivered = (self.clock(), f.degrees)  # Timestamp successful P, before lock contention.
                with self.lock:
                    self.last = f
                    self.done += 1
                    self._publish_motion(delivered)
                # Skip no waypoints and never burst to catch up after a scheduling delay.
                next_tick = max(next_tick + period, now + period*.95)
        except LinkFault as exc:
            problem = str(exc)
        except Exception:
            problem = 'LINK_FAILED'
        finally:
            with self.lock:
                self.phase = 'stopping'
                self._publish_motion()
            try:
                self.link.send('D')
            except Exception:
                problem = 'STOP_UNCONFIRMED'
            with self.lock:
                self.error = problem
                self.result = 'fault' if problem else 'stopped' if self.cancel.is_set() else 'done'
                self.phase = 'fault' if problem else 'idle'
                self.until = self.clock() + (10 if self.link.hardware else .5)
                self._reset_permit()
                self._publish_motion()

    def stop(self):
        with self.lock:
            self._reset_permit()
            if self.phase in ('starting','playing','stopping'):
                self.cancel.set()
                self.phase = 'stopping'
            elif self.phase == 'idle':
                self.result = 'stopped'
            self._publish_motion()
            return self.status()

    def close(self):
        with self.lock:
            self.closing = True
            self.stop()
            thread = self.worker
        if thread:
            thread.join()
        self.link.close()
