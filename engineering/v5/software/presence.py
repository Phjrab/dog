"""Optional owner-carried BLE beacon. A hint for the greeting only, never an access key."""
import argparse
import asyncio
import time
import uuid
from collections import deque
from store import init, connect, presence, put, get


class Detector:
    def __init__(self, threshold=-68, home=False):
        self.threshold, self.home = threshold, home
        self.samples = deque(maxlen=3)
        self.last = time.monotonic()

    def sample(self, now, rssi=None):
        if rssi is not None and -127 <= rssi <= 0 and rssi >= self.threshold - (8 if self.home else 0):
            self.last = now
            if not self.home:
                if not self.samples or now - self.samples[-1] >= 0.7:
                    self.samples.append(now)
                if len(self.samples) == 3 and now - self.samples[0] <= 12:
                    self.home = True
                    self.samples.clear()
                    return 'home'
        if self.home and now - self.last >= 120:
            self.home = False
            return 'away'
        return None


async def monitor(service, threshold):
    from bleak import BleakScanner
    path = init()
    with connect(path) as db:
        was_home = get(db, 'presence') == 'home' and get(db, 'source') == 'ble'
    detector = Detector(threshold, was_home)
    def update(rssi=None):
        event = detector.sample(time.monotonic(), rssi)
        if event:
            with connect(path, True) as db:
                presence(db, event, 'ble')

    def advertisement(device, adv):
        if service in (s.lower() for s in adv.service_uuids):
            update(adv.rssi)

    async with BleakScanner(detection_callback=advertisement, service_uuids=[service]):
        while True:
            with connect(path, True) as db:
                put(db, ble_seen=int(time.time()))
            update()
            await asyncio.sleep(5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--service', required=True, type=uuid.UUID,
                        help='Unique 128-bit service UUID advertised by your BLE tag')
    parser.add_argument('--threshold', type=int, default=-68)
    args = parser.parse_args()
    if not -100 <= args.threshold <= -30:
        parser.error('Choose a threshold between -100 and -30 dBm')
    asyncio.run(monitor(str(args.service), args.threshold))
