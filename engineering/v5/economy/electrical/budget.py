"""E1 DC power screen. Assumed currents only. Never connects to any equipment."""
import argparse
import csv
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PACK_WH = 48.96
PACK_NOMINAL_V = 14.4
PACK_TARGET_A, PACK_MAX_A = 4, 5
ADAPTER_V, ADAPTER_LIMIT_A = 19, 8
BUCK_IC_A = 10  # LM61495 nameplate, not the assembled board's thermal rating
PATH_EFF, BUCK_EFF, CHARGE_EFF = .96, .90, .88
CHANNELS = [
    ('H1', 'pitch', '2', 'PWM0', 'E1-HP'),
    ('H1', 'roll', '3', 'PWM1', 'E1-HR'),
    ('C1', 'yaw', '4', 'PWM2', 'E1-CY'),
    ('T1', 'tail', '6', 'PWM3', 'E1-TT'),
]
# Jetson DC input incl. camera, 5 V auxiliary amps, four assumed servo amps, sustained?
PROFILES = {
    'idle': (12, .35, (.02, .02, .02, .02), True),
    'interaction': (20, .40, (.50, .35, .35, .30), True),
    'greeting_peak': (20, .40, (.95, .80, .75, .70), False),
    'jetson_heavy_peak': (25, .40, (.95, .80, .75, .70), False),
    'pitch_fault_assumed': (20, .40, (2, .35, .35, .30), False),
    'all_fault_assumed': (20, .40, (2, 2, 2, 2), False),
}


def check_pwm(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        table = csv.reader(f, strict=True)
        fields = ('module role logical_no channel key model supply return signal_v '
                  'frequency_hz reference_us enabled_on_boot').split()
        if next(table, None) != fields:
            raise ValueError('PWM 열 이름 또는 순서 불일치')
        rows = list(table)
    if len(rows) != 4:
        raise ValueError('독립 채널 네 개가 필요합니다.')
    shared = ['MG92B', 'SERVO_5V', 'SYS_GND', '5', '50', '1500', 'no']
    for row, channel in zip(rows, CHANNELS):
        if row != [*channel, *shared]:
            raise ValueError(f'{channel[1]} 전원·신호·채널·초깃값 확인 필요')


def estimate(jetson_w, aux_a, motors, sustained=False, *, rail_v=5, pack_v=12,
             charge_a=1.5, usable=.8):
    values = [jetson_w, aux_a, rail_v, pack_v, charge_a, usable, *motors]
    if len(motors) != 4 or not all(math.isfinite(v) and v >= 0 for v in values):
        raise ValueError('네 축과 전력 가정은 유한한 0 이상의 값이어야 합니다.')
    if not (5 <= rail_v <= 6 and 9 < pack_v <= 16.8 and 0 < usable <= 1 and charge_a <= 2):
        raise ValueError('검토 범위는 5~6 V 레일, 9 V 초과~16.8 V 팩, 0~2 A 충전, 0 < usable ≤ 1입니다.')
    servo_a = sum(motors)
    servo_w, aux_w = rail_v * servo_a, 5 * aux_a
    source_w = (jetson_w + (servo_w + aux_w) / BUCK_EFF) / PATH_EFF
    if not math.isfinite(source_w) or not source_w:
        raise ValueError('유효한 총 소비전력을 입력하세요.')
    pack_a = source_w / pack_v
    charge_w = 16.8 * charge_a / CHARGE_EFF
    adapter_a = (source_w + charge_w) / ADAPTER_V
    screen = ('over_5A' if pack_a > PACK_MAX_A else
              'over_4A_target' if pack_a > PACK_TARGET_A else 'within_target')
    def remaining_servo_a(limit):
        # A negative result means that the host/aux alone exceed this input budget.
        return ((limit * pack_v * PATH_EFF - jetson_w) * BUCK_EFF - aux_w) / rail_v
    hours = ''
    if sustained and screen == 'within_target' and servo_a < BUCK_IC_A:
        hours = PACK_WH * usable / source_w
    return dict(jetson_W=jetson_w, aux5_A=aux_a, rail_V=rail_v, pitch_A=motors[0],
                roll_A=motors[1], yaw_A=motors[2], tail_A=motors[3], sum_servo_A=servo_a,
                servo_W=servo_w, pack_W=source_w, nominal_A=source_w/PACK_NOMINAL_V,
                check_V=pack_v, check_A=pack_a, screen=screen, estimated_h=hours,
                servo_sum_at_4A=remaining_servo_a(PACK_TARGET_A),
                servo_sum_at_5A=remaining_servo_a(PACK_MAX_A),
                rail_screen='at_or_over_10A_IC' if servo_a >= BUCK_IC_A else 'thermal_test_needed',
                charge_assumed_A=charge_a, adapter_A=adapter_a,
                adapter_margin_A=ADAPTER_LIMIT_A-adapter_a)


def results(args):
    common = dict(pack_v=args.pack_v, charge_a=args.charge_a, usable=args.usable)
    if args.sensitivity:
        # Vary assumed fault current and rail voltage independently. No motor model is implied.
        for voltage in (5, 5.25, 6):
            for amps in (1, 1.5, 2, 2.5, 3):
                yield 'four_axis_hypothesis', estimate(20, .4, [amps]*4, rail_v=voltage, **common)
    elif args.custom:
        host, aux, *motors = args.custom
        yield 'custom_sustained', estimate(host, aux, motors, True, rail_v=args.rail_v, **common)
    else:
        for name, values in PROFILES.items():
            yield name, estimate(*values, rail_v=args.rail_v, **common)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pwm', type=Path, default=ROOT/'pwm.csv')
    parser.add_argument('--pack-v', type=float, default=12)
    parser.add_argument('--charge-a', type=float, default=1.5)
    parser.add_argument('--usable', type=float, default=.8)
    parser.add_argument('--rail-v', type=float, default=5)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--sensitivity', action='store_true', help='Sweep 5, 5.25 and 6 V')
    group.add_argument('--custom', type=float, nargs=6,
                       metavar=('HOST_W','AUX_A','PITCH_A','ROLL_A','YAW_A','TAIL_A'))
    args = parser.parse_args()
    if args.sensitivity and args.rail_v != 5:
        parser.error('민감도 모드는 자체 전압 목록을 사용합니다.')
    try:
        check_pwm(args.pwm)
        writer = None
        for profile, row in results(args):
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=['profile', *row], lineterminator='\n')
                writer.writeheader()
            writer.writerow(dict(profile=profile,
                                 **{k:round(v, 3) if isinstance(v, float) else v for k,v in row.items()}))
    except (ValueError, csv.Error, OSError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
