"""Offline H1/C1/T1 electrical contract check. Never accesses hardware."""
import argparse
import csv
from math import isfinite
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PORT_FIELDS = 'link source destination key power nominal_v return signal logic_v termination'.split()
AXIS_FIELDS = 'role logical_no link protocol baud model_no dxl_id'.split()
DXL = '1:GND|2:VDD|3:DATA'

# Independent expectations: a mistake in an edited wiring sheet must fail.
PORTS = {
    'adapter': 'External.19V C1.PMM20-NC.DC DC19 DC_IN 19 DC_RET none - TBD',
    'pack': 'C1.RRC2054 C1.PMM20-NC.BAT BAT4S PACK 14.4 OEM_BAT_NEG SMBus OEM OEM_TBD',
    'system': 'C1.PMM20-NC.SYS C1.PDB.J1 SYS SYS_RAW variable SYS_GND none - TBD',
    'jetson': 'C1.PDB.J2 C1.P3766.DC DC_OUT SYS_PROTECTED variable SYS_GND none - DC_JACK',
    'status': 'C1.PMM20-NC.UI C1.PDB.M1 MON none - SYS_GND SMBus_GPIO OEM OEM_TBD',
    'control': 'C1.P3766.USB_HOST2 C1.PDB.M2 CTRL VBUS_SENSE 5 USB_GND USB_CDC USB USB_DEVICE',
    'aux': 'C1.PDB.U2 C1.PDB.M2 AUX AUX_PRE_CUT 5 SYS_GND none - ON_BOARD',
    'head': f'C1.PDB.J3 H1.2XC430-W250-T H12 SW12 12 SYS_GND DXL_H 5 {DXL}',
    'eye': 'C1.P3766.USB_HOST1 H1.B0520 CAM USB_VBUS 5 USB_GND USB2_UVC USB OEM_USB',
    'yaw': f'C1.PDB.J4.Y C1.XL330-M288-T Y5 SW5 5 SYS_GND DXL_L 3.3 {DXL}',
    'tail': f'C1.PDB.J4.T T1.XL330-M288-T T5 SW5 5 SYS_GND DXL_L 3.3 {DXL}',
}
AXES = {
    'pitch': '2 head 2.0 57600 1160',
    'roll': '3 head 2.0 57600 1160',
    'yaw': '4 yaw 2.0 57600 1200',
    'tail': '6 tail 2.0 57600 1200',
}
MODULES = {
    'H1': {'head', 'eye'},
    'C1': {'adapter', 'pack', 'system', 'jetson', 'status', 'control', 'aux', 'yaw'},
    'T1': {'tail'},
    'all': set(PORTS),
}


def read_table(path, header):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        rows = csv.reader(f, strict=True)
        if next(rows, None) != header:
            raise ValueError(f'{path} 열 이름이나 순서 오류')
        table = {}
        for row in rows:
            if len(row) != len(header) or not row[0] or row[0] in table:
                raise ValueError(f'{path} {rows.line_num}행 누락, 열 개수 또는 중복 오류')
            table[row[0]] = row[1:]
        return table


def compare(table, fields, rules, selected):
    if set(table) != selected:
        raise ValueError(f'{fields[0]} 목록 불일치 {sorted(set(table) ^ selected)}')
    for key, values in table.items():
        # The two physical head IDs are assigned per assembly, checked together in plan().
        expected_values = rules[key].split()
        if fields == AXIS_FIELDS:
            expected_values.append(values[-1])
        if len(expected_values) != len(values):
            raise ValueError(f'{key} 검사 규격과 열 개수 불일치')
        for name, observed, expected in zip(fields[1:], values, expected_values):
            if observed != expected:
                raise ValueError(f'{key}.{name} 입력 {observed!r}, 필요 {expected!r}')


def plan(module='all', ports=None, axes=None):
    links = MODULES[module]
    roles = {k for k, v in AXES.items() if v.split()[1] in links}
    wiring = read_table(ports or HERE/'connections.csv', PORT_FIELDS)
    motors = read_table(axes or HERE/'axes.csv', AXIS_FIELDS)
    # Custom exports must match their selected scope exactly. Built-in sheets are complete.
    compare(wiring, PORT_FIELDS, PORTS, links if ports else set(PORTS))
    compare(motors, AXIS_FIELDS, AXES, roles if axes else set(AXES))
    ids = {role: v[-1] for role, v in motors.items() if role in roles}
    if 'pitch' in ids and {ids['pitch'], ids['roll']} != {'1', '2'}:
        raise ValueError('2XC에는 서로 다른 실제 주소 1, 2를 매핑하세요.')
    for k, expected in [('yaw', '4'), ('tail', '6')]:
        if k in ids and ids[k] != expected:
            raise ValueError(f'{k}.dxl_id 필요 {expected}')
    return ids


def checklist(module, ids):
    """Order is part of the written procedure. Numeric pairs are inclusive design screens."""
    links = MODULES[module]
    yield 'support_torque_off_shutdown', 'OK'
    yield 'adapter_battery_usb_isolated_zero_voltage', 'OK'
    yield 'key_pinout_common_ground_no_shorts', 'OK'
    yield 'dummy_load_current_cutoff_verified', 'OK'
    for link, band in [('jetson', (9, 20)), ('head', (11.4, 12.6)), ('eye', (4.75, 5.25)),
                       ('yaw', (4.75, 5.25)), ('tail', (4.75, 5.25))]:
        # A replacement body must be tested at *all* outputs with dummy loads.
        if link in links or module == 'C1':
            yield f'{link}_min_V', band
            yield f'{link}_max_V', band
    yield 'all_sources_isolated_zero_again', 'OK'
    yield 'latched_unloaded_no_cable_pinch', 'OK'
    yield 'torque_disabled_no_startup_or_goal_enable', 'OK'
    yield 'protocol2_57600_no_shadow_or_unexpected_id', 'OK'
    for role, spec in AXES.items():
        if role in ids:
            yield f'{role}_model', spec.split()[-1]
            yield f'{role}_dxl_id', ids[role]
    if 'eye' in links:
        yield 'uvc_no_disconnect', 'OK'
    yield 'powered_down_before_linkage', 'OK'


def inspect(module, ids, path):
    table = read_table(path, ['step', 'value'])
    expected = dict(checklist(module, ids))
    if list(table) != list(expected):
        raise ValueError('교체 기록의 단계가 빠졌거나 순서가 달라졌습니다.')
    for key, (v,) in table.items():
        rule = expected[key]
        if isinstance(rule, tuple):
            try:
                val = float(v)
            except ValueError:
                raise ValueError(f'{key} 실측 전압 입력 필요') from None
            if not isfinite(val) or not rule[0] <= val <= rule[1]:
                raise ValueError(f'{key} 허용 검토 범위 {rule[0]}~{rule[1]} V')
            if key.endswith('_max_V') and val < float(table[key.replace('_max_V', '_min_V')][0]):
                raise ValueError(f'{key} 최대값이 최소값보다 작습니다.')
        elif v != rule:
            raise ValueError(f'{key} 기록 누락 또는 불일치')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--module', choices=MODULES, default='all')
    p.add_argument('--ports', type=Path, help='Custom connections.csv for this scope')
    p.add_argument('--axes', type=Path, help='Custom axes.csv for this scope')
    g = p.add_mutually_exclusive_group()
    g.add_argument('--template', action='store_true', help='Print blank inspection CSV')
    g.add_argument('--record', type=Path, help='Check recorded measurements and sequence')
    args = p.parse_args()
    try:
        ids = plan(args.module, args.ports, args.axes)
        if args.template:
            writer = csv.writer(sys.stdout, lineterminator='\n')
            writer.writerow(['step', 'value'])
            writer.writerows((k, '') for k, _ in checklist(args.module, ids))
            return 0
        if args.record:
            inspect(args.module, ids, args.record)
    except (OSError, ValueError, csv.Error) as exc:
        print('검토 중단 —', exc, file=sys.stderr)
        return 1
    print(args.module, '접속표·교체 기록 일치' if args.record else '접속표만 일치 / 현물 미검증',
          '· 통전 또는 구동 승인 없음')
    return 0


if __name__ == '__main__':
    sys.exit(main())
