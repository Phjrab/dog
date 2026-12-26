"""E1 serial framing. One owner and exactly one outstanding command, never retried."""
import binascii
import os
import re
import secrets
import select
import time


class LinkFault(RuntimeError):
    pass


def packet(payload):
    data = payload.encode('ascii')
    crc = binascii.crc_hqx(data, 0xffff)
    return data + f'*{crc:04X}\n'.encode('ascii')


def ack(data, seq, state):
    if data == packet(f'K,{seq},{state}'):
        return
    match = re.fullmatch(rb'(E,(?:0|[1-9][0-9]{0,4}),([A-Z_]{1,24}))\*[0-9A-F]{4}\n', data)
    if match and packet(match[1].decode()) == data:
        raise LinkFault('MCU_' + match[2].decode())
    raise LinkFault('BAD_ACK')


class SerialLink:
    hardware = True

    def __init__(self, path):
        import serial
        if not os.path.isabs(path) or not os.path.realpath(path).startswith('/dev/'):
            raise ValueError('USB 직렬 장치의 절대 경로가 필요합니다.')
        self.port = serial.Serial(str(path), 115200, exclusive=True, timeout=0, write_timeout=.035)
        self.seq = secrets.randbelow(65536)
        self.port.reset_input_buffer()

    def send(self, kind, pulses=()):
        self.seq = (self.seq + 1) % 65536
        body = ','.join(map(str, (kind, self.seq, *pulses)))
        request = packet(body)
        deadline = time.monotonic() + .075
        if self.port.write(request) != len(request):
            raise LinkFault('SHORT_WRITE')
        data = bytearray()
        while b'\n' not in data:
            remain = deadline - time.monotonic()
            if remain <= 0 or not select.select([self.port], [], [], remain)[0]:
                raise LinkFault('ACK_TIMEOUT')
            partial = os.read(self.port.fileno(), 64)
            if not partial:
                raise LinkFault('USB_LOST')
            data.extend(partial)
            if len(data) > 63:
                raise LinkFault('BAD_ACK')
        if time.monotonic() > deadline:
            raise LinkFault('ACK_TIMEOUT')
        ack(bytes(data), self.seq, 'DISARMED' if kind == 'D' else 'ARMED')

    def close(self):
        self.port.close()


class Simulation:
    hardware = False

    def __init__(self):
        self.previous = None

    def send(self, kind, pulses=()):
        if kind == 'D':
            self.previous = None
            return
        if len(pulses) != 4:
            raise LinkFault('CHANNELS')
        if kind == 'A':
            if self.previous or any(not 1450 <= p <= 1550 for p in pulses):
                raise LinkFault('NEUTRAL')
        elif kind == 'P':
            if not self.previous or any(not 1100 <= p <= 1900 or abs(p-b) > 20
                                        for p,b in zip(pulses, self.previous)):
                raise LinkFault('STEP')
        else:
            raise LinkFault('PROTOCOL')
        self.previous = pulses

    def close(self):
        self.previous = None
