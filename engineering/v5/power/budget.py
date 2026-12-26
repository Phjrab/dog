"""Battery and adapter budget for V5. Illustrative DC assumptions, not controller settings."""
import argparse
import csv
import math
import sys

ENERGY_WH = 48.96
NOMINAL_V = 14.4
BATTERY_MAX_A = 5
BATTERY_TARGET_A = 4
PATH_EFF = .96
CONVERTER_EFF = .90
CHARGE_EFF = .88
EXTERNAL_V = 19
EXTERNAL_MAX_A = 8
PROFILES = {
    # Jetson input watts, 12 V two-axis current, 5 V servo current, 5 V auxiliaries.
    'idle': (12, .08, .10, .35),
    'interaction': (20, .50, .65, .40),
    'greeting_peak': (20, 1.0, 1.20, .40),
    'four_axis_stall_fault': (20, 2*1.40, 2*1.47, .40),
}


def estimate(jetson, axes12, servos5, aux5, battery_v=12, charge_a=1.5, usable=.8):
    values = (jetson,axes12,servos5,aux5,charge_a,battery_v,usable)
    if not all(math.isfinite(v) and v >= 0 for v in values) or not 0 < usable <= 1:
        raise ValueError('Use finite non-negative loads and 0 < usable <= 1')
    if not 9 < battery_v <= 16.8 or charge_a > 2:
        raise ValueError('Use a battery evaluation point above 9 V through 16.8 V, charge assumption 0..2 A')
    watts12, watts5 = 12*axes12, 5*(servos5+aux5)
    load = jetson + (watts12 + watts5) / CONVERTER_EFF
    pack = load / PATH_EFF
    if pack <= 0:
        raise ValueError('Enter a nonzero load')
    charge = 16.8*charge_a / CHARGE_EFF
    adapter = (pack + charge) / EXTERNAL_V
    batt = pack / battery_v
    status = 'over_pack_max' if batt > BATTERY_MAX_A else ('over_target' if batt > BATTERY_TARGET_A else 'within_target')
    return dict(jetson_W=jetson, axes12_A=axes12, servos5_A=servos5, aux5_A=aux5,
                sys_W=load, battery_W=pack, at_14V4_A=pack/NOMINAL_V, check_V=battery_v,
                check_A=batt, battery_screen=status, estimated_h=ENERGY_WH*usable/pack,
                charge_assumed_A=charge_a, adapter_W=pack+charge, adapter_A=adapter,
                adapter_room_8A=EXTERNAL_MAX_A-adapter, adapter_room_4A=4-adapter,
                rail5_screen='over_ic_rating' if servos5+aux5 > 5 else 'thermal_test_needed')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--custom', type=float, nargs=4, metavar=('JETSON_W','AXES_12V_A','SERVOS_5V_A','AUX_5V_A'))
    p.add_argument('--battery-v', type=float, default=12)
    p.add_argument('--charge-a', type=float, default=1.5)
    p.add_argument('--usable', type=float, default=.8)
    args=p.parse_args()
    profiles={'custom':args.custom} if args.custom else PROFILES
    writer=None
    for name, values in profiles.items():
        try:
            row=estimate(*values, battery_v=args.battery_v, charge_a=args.charge_a, usable=args.usable)
        except ValueError as exc:
            p.error(str(exc))
        if name.endswith(('_fault', '_peak')) or row['battery_screen'] != 'within_target':
            row['estimated_h']=''
        if not writer:
            writer=csv.DictWriter(sys.stdout,fieldnames=['profile',*row],lineterminator='\n')
            writer.writeheader()
        writer.writerow(dict(profile=name, **{k:round(v,3) if isinstance(v,float) else v for k,v in row.items()}))


if __name__=='__main__':
    main()
