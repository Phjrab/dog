"""Exercise only the local stdin/stdout simulator and optionally inspect RP2040 files."""
import argparse
import binascii
from pathlib import Path
import select
import struct
import subprocess
import time


def require(ok, message):
    if not ok:
        raise ValueError(message)


def wire(payload):
    data = payload.encode('ascii')
    return data + f'*{binascii.crc_hqx(data, 0xffff):04X}\n'.encode('ascii')


def protocol(host, enabled):
    args = [str(host.resolve())]
    if enabled:
        args.extend(['--enable', '--interlock-ok'])
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as process:
        def send(payload, expected):
            request = wire(payload)
            process.stdin.write(request)
            require(select.select([process.stdout], [], [], 1)[0], 'No response')
            answer = process.stdout.readline(64)
            require(answer == wire(expected), f'{payload} -> {answer!r}')

        try:
            send('D,65535', 'K,65535,DISARMED')
            if not enabled:
                send('A,0,1500,1500,1500,1500', 'E,0,INTERLOCK')
            else:
                send('A,0,1500,1500,1500,1500', 'K,0,ARMED')
                for seq in range(1, 11):
                    time.sleep(.020)
                    send(f'P,{seq},{1500+seq},1500,1500,1500', f'K,{seq},ARMED')
                time.sleep(.240)
                send('P,11,1510,1500,1500,1500', 'E,11,TIMEOUT')
                send('A,12,1500,1500,1500,1500', 'E,12,SYNC')
            send('D,9', 'K,9,DISARMED')
        finally:
            process.stdin.close()
            if process.poll() is None:
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
        require(process.wait() == 0, 'Simulator exited with an error')


def inspect(uf2, binary):
    data = uf2.read_bytes()
    raw = binary.read_bytes()
    require(0 < len(data) and len(data) % 512 == 0, 'Invalid UF2 length')
    count = len(data) // 512
    reconstructed = bytearray()
    for i in range(count):
        record = data[512*i:512*(i+1)]
        fields = struct.unpack_from('<8I', record)
        expected = (0x0A324655, 0x9E5D5157, 0x2000, 0x10000000 + 256*i,
                    256, i, count, 0xE48BFF56)
        require(fields == expected and struct.unpack_from('<I', record, 508)[0] == 0x0AB16F30,
                f'Invalid header or family in block {i}')
        reconstructed.extend(record[32:288])
    require(len(raw) <= len(reconstructed) <= 2*1024*1024, 'Size outside Pico flash')
    require(len(reconstructed) - len(raw) < 256, 'Unexpected trailing data')
    require(reconstructed[:len(raw)] == raw, 'UF2 and BIN bytes differ')
    print(f'RP2040 UF2: {count} blocks / {len(raw)} matching binary bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host', type=Path)
    parser.add_argument('--uf2', type=Path)
    parser.add_argument('--bin', type=Path)
    options = parser.parse_args()
    if bool(options.uf2) != bool(options.bin):
        parser.error('Supply --uf2 and --bin together')
    protocol(options.host, False)
    protocol(options.host, True)
    print('Virtual MCU: independent CRC, default lockout, wrap, 20 ms stream and timeout OK')
    if options.uf2:
        inspect(options.uf2, options.bin)
