"""Exactly one serial writer. A hardware permit authorizes one gesture, never a queue."""
import math
import secrets
import threading
import time

from .link import LinkFault
from .planner import HZ


class Refused(ValueError):
    pass


class Controller:
    def __init__(self, link, plans, clock=time.monotonic):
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
        try:
            link.send('D')
        except Exception:
            link.close()
            raise
        self.phase = 'idle'
        self._reset_permit()

    def _reset_permit(self):
        self.permit = '' if self.link.hardware else 'simulation'
        self.expires = 0.
        self.ticket = secrets.token_hex(12)

    def status(self):
        with self.lock:
            now = self.clock()
            if self.link.hardware and self.permit and now >= self.expires:
                self._reset_permit()
            ready = self.phase == 'idle' and now >= self.until and not self.closing
            manual = ready and self.permit in ('dashboard', 'simulation')
            arrival = ready and self.permit in ('arrival', 'simulation')
            return dict(mode='usb' if self.link.hardware else 'simulation', phase=self.phase,
                        action=self.action, result=self.result, error=self.error,
                        manual=manual, arrival=arrival, ticket=self.ticket if manual else '',
                        expires_in=max(0, math.ceil(self.expires-now)) if self.permit else 0,
                        cooldown=max(0, math.ceil(self.until-now)),
                        done=self.done, frames=self.total,
                        joint_deg=[round(x, 2) for x in self.last.degrees] if self.last else [],
                        pwm_us=list(self.last.pulses) if self.last else [])

    def allow(self, source, seconds):
        with self.lock:
            if not self.link.hardware:
                raise Refused('시뮬레이션은 별도 허용 없이 실행할 수 있어요.')
            if (source not in ('dashboard','arrival') or type(seconds) is not int
                    or not 1 <= seconds <= (30 if source == 'dashboard' else 3600)):
                raise Refused('허용 대상과 시간을 확인하세요.')
            if self.closing or self.phase != 'idle' or self.clock() < self.until:
                raise Refused('정지 상태와 동작 간 대기 시간을 확인하세요.')
            self.permit = source
            self.ticket = secrets.token_hex(12)
            self.expires = self.clock() + seconds
            self.issued_wall = time.time()
            self.result = ''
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
            self.permit = self.ticket = ''
            self.expires = 0.
            self.action, self.result, self.phase = action, '', 'starting'
            self.done, self.total, self.last = 0, len(self.plans[action]), None
            self.cancel.clear()
            self.worker = threading.Thread(target=self._play, args=(self.plans[action],),
                                           name='e1-writer', daemon=False)
            self.worker.start()
            return self.status()

    def _play(self, frames):
        problem = ''
        try:
            self.link.send('D')
            if self.cancel.is_set():
                return
            self.link.send('A', frames[0].pulses)
            with self.lock:
                if not self.cancel.is_set():
                    self.phase = 'playing'
            period = 1./HZ
            next_tick = self.clock() + period
            for f in frames:
                if self.cancel.wait(max(0., next_tick-self.clock())):
                    break
                now = self.clock()
                if now - next_tick > .060:
                    raise LinkFault('LATE_FRAME')
                if self.cancel.is_set():
                    break
                self.link.send('P', f.pulses)
                with self.lock:
                    self.last = f
                    self.done += 1
                # Skip no waypoints and never burst to catch up after a scheduling delay.
                next_tick = max(next_tick + period, now + period*.95)
        except LinkFault as exc:
            problem = str(exc)
        except Exception:
            problem = 'LINK_FAILED'
        finally:
            with self.lock:
                self.phase = 'stopping'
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

    def stop(self):
        with self.lock:
            self._reset_permit()
            if self.phase in ('starting','playing','stopping'):
                self.cancel.set()
                self.phase = 'stopping'
            elif self.phase == 'idle':
                self.result = 'stopped'
            return self.status()

    def close(self):
        with self.lock:
            self.closing = True
            self.stop()
            thread = self.worker
        if thread:
            thread.join()
        self.link.close()
