"""R2 mass and inverse-dynamics screen. Local CSV files only. No device access."""
from dataclasses import dataclass
from pathlib import Path
from itertools import product
import csv
import sys
import json
from hashlib import sha256
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
V5 = HERE.parents[1]
sys.path[:0] = [str(V5), str(V5 / 'design')]
from revision.assembly import merged, group
from revision.tail.upgrade import INPUT, THROW, translation
from revision.neck.upgrade import GEARS
from frame import PIVOT, TAIL, to_tri, trimesh

AXES = ('yaw', 'pitch', 'roll', 'tail')
N = np.array([1., 4., 2., 1.])
ETA = np.array([.85, .75, .75, .65])
STALL = 3.1 * .0980665
REFERENCE = .20 * STALL
GRAVITY = 9.80665
FRICTION = .010
MARGIN = 2.
INPUTS = {
    'video': V5 / 'motion/greeting-poses.csv',
    'preview': V5 / 'software/drive/preview.csv',
    'scale': V5 / 'software/drive/example.json',
}
P = PIVOT * .001
TX = np.array(GEARS['Pitch_input'][4]) * .001
TY = np.array(GEARS['Roll_pinion'][4]) * .001
# A point anywhere on the roll pinion shaft is suitable for a rotation about Y.
MOTION = {
    'yaw': (0,), 'pitch': (0, 1), 'head': (0, 1, 2),
    'pinion_x': (0, 1), 'pinion_y': (0, 1, 2),
    'tail': (3,), 'tail_input': (3,), 'tail_link': (3,),
}


def write(name, rows):
    with (HERE / name).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 9) if isinstance(v, (float, np.floating)) else v for k, v in row.items()})


@dataclass
class Body:
    name: str
    kind: str
    kg: float
    center: np.ndarray
    inertia: np.ndarray
    basis: str
    extra: float


def body(name, kind, tri, extra=0.):
    """Evaluate the existing mesh once. Centre positions are absolute metres."""
    assert tri.is_volume, name
    tri.apply_scale(.001)
    grams = {'H1_release_1': 1.2, 'H1_release_2': 1.2, 'Eye_camera': 12.,
             'MG92B_pitch': 14., 'MG92B_roll': 14.}.get(name)
    rho = 1200.
    if name in GEARS or name in {'Tail_spindle', 'T1_rod', 'T1_crank'}:
        rho = 2700.
    elif name in {'Trunnion', 'Roll_output_E1'} or any(
            x in name for x in ('_bolt_', '_nut_', '_retainer', '_clip', '_screw', '_pin', '_thrust')):
        rho = 7800.
    mass = tri.volume * rho if grams is None else grams / 1000
    mass += extra / 1000
    basis = f'{rho:g} kg/m3' if grams is None else f'{grams:g} g fixed'
    return Body(name, kind, mass, tri.center_mass, tri.moment_inertia * (mass / tri.volume), basis, extra)


def bodies(parts, skin):
    items = [body(n, group(p), to_tri(p.m), {'Head_carrier': 15., 'H1_PWM_fork': 8.}.get(n, 0.))
             for n, p in parts.items() if group(p) != 'fixed']
    for panel, kind, wool_g in [('head', 'head', 20.), ('tail', 'tail', 6.)]:
        for suffix in ('', '-mount'):
            path = V5 / 'shell/assembled' / f'{skin}-{panel}{suffix}.stl'
            items.append(body(path.stem, kind, trimesh.load_mesh(path),
                              wool_g if skin == 'felt' and not suffix else 0.))
    assert {b.kind for b in items} == set(MOTION)
    return items


def trajectories():
    """Yield (source, action, Hz, joint-angle sequence) in yaw, pitch, roll, tail order."""
    with INPUTS['video'].open() as f:
        movie = list(csv.DictReader(f))
    assert len(movie) == 169
    assert np.allclose([float(r['time_s']) for r in movie], np.arange(len(movie))/24, atol=1.e-6)
    yield 'video', 'greet', 24, np.array([[float(r[k+'_deg']) for k in (*AXES[:3], 'wag')] for r in movie])
    with INPUTS['preview'].open() as f:
        commands = list(csv.DictReader(f))
    calibration = json.loads(INPUTS['scale'].read_text())['axes']
    for action in dict.fromkeys(r['action'] for r in commands):
        rows = [r for r in commands if r['action'] == action]
        assert np.allclose([float(r['time_s']) for r in rows], np.arange(len(rows))/50, atol=1.e-6)
        target = np.array([[float(r[k+'_deg']) for k in AXES] for r in rows])
        reconstructed = np.empty_like(target)
        for j, (axis, channel) in enumerate(zip(AXES, (2, 0, 1, 3))):
            cal = calibration[axis]
            us = np.array([int(r[f'pwm{channel}_us']) for r in rows])
            gain = cal['direction'] * cal['us_per_motor_deg'] * N[j]
            error = us - cal['center_us'] - target[:, j] * gain
            assert np.max(np.abs(error)) <= .5001, (action, axis)
            reconstructed[:, j] = (us - cal['center_us']) / gain
        yield 'target', action, 50, target
        yield 'pwm', action, 50, reconstructed


def rotations(q):
    a, b, c, t = q.T
    def rotation(axis, ang):
        return Rotation.from_euler(axis, ang[:, None], degrees=True).as_matrix()
    yaw = rotation('z', a)
    pitch = yaw @ rotation('x', b)
    head = pitch @ rotation('y', c)
    tail = rotation('z', t)
    TIN, TOUT = INPUT*.001, TAIL*.001
    axis = (yaw[:, :, 2], yaw[:, :, 0], pitch[:, :, 1], tail[:, :, 2])
    # For each rigid body R @ world_neutral_position + offset is the current position.
    # Keys 0..3 hold each joint's angular Jacobian and a point on the moving axis.
    az = {0: (axis[0], P)}
    ax = {**az, 1: (axis[1], P)}
    ay = {**ax, 2: (axis[2], P)}
    x = yaw @ (TX-P) + P
    y = pitch @ (TY-P) + P
    px = yaw @ rotation('x', -4*b)
    py = pitch @ rotation('y', -2*c)
    off = np.array([translation(deg) for deg in t])*.001
    return dict(
        yaw=(yaw, P-yaw@P, az),
        pitch=(pitch, P-pitch@P, ax),
        head=(head, P-head@P, ay),
        pinion_x=(px, x-px@TX, {**az, 1: (-4*axis[1], x)}),
        pinion_y=(py, y-py@TY, {**ax, 2: (-2*axis[2], y)}),
        tail=(tail, TOUT-tail@TOUT, {3: (axis[3], TOUT)}),
        tail_input=(tail, TIN-tail@TIN, {3: (axis[3], TIN)}),
        tail_link=(np.broadcast_to(np.eye(3), tail.shape), off, {3: (0.*axis[3], None)})
    )


def dpos(g, pos, angular, origin, q):
    if g == 'tail_link':
        u = np.radians(q[:, 3])
        return THROW * .001 * np.stack((np.sin(u), -np.cos(u), np.zeros_like(u)), axis=1)
    return np.cross(angular, pos-origin)


def verify(parts, items):
    """Check CAD poses and Jacobians independently of torque evaluation."""
    test = np.array([[0., 0., 0., 0.], [30., -15., 12., 18.], [-17., 8., -9., -13.]])
    mats = rotations(test)
    eps = 1.e-6
    pm = []
    for e in np.eye(4):
        pm.append([rotations(test + np.degrees(shift * eps) * e) for shift in [-1, 1]])
    pos_err = jac_err = rot_err = 0.
    for b in items:
        g = b.kind
        R, offset, jj = mats[g]
        pos = R@b.center + offset
        if b.name in parts:
            truth = [to_tri(parts[b.name].posed(*q)).center_mass for q in test]
            pos_err = max(pos_err, float(np.abs(pos*1000-truth).max()))
        assert tuple(jj) == MOTION[g]
        for j, (w, o) in jj.items():
            jv = dpos(g, pos, w, o, test)
            (r0, o0, _), (r1, o1, _) = [z[g] for z in pm[j]]
            diff = (r1@b.center + o1 - (r0@b.center + o0))/(2*eps)
            jac_err = max(jac_err, float(np.abs(jv-diff).max()))
            W = (r1-r0)@R.transpose(0, 2, 1)/(2*eps)
            rot_err = max(rot_err, float(np.abs(W[:, [2, 0, 1], [1, 2, 0]]-w).max()))
    assert pos_err < 1.e-4 and jac_err < 1.e-7 and rot_err < 1.e-7
    return dict(max_CAD_center_error_mm=pos_err, max_position_Jacobian_error_m_rad=jac_err,
                max_angular_Jacobian_error=rot_err)


def torque(items, q, hz=None):
    """Project forces and angular momentum at each body's own COM via J.T."""
    mats = rotations(q)
    grav = np.zeros_like(q, dtype=float)
    dyn = np.zeros_like(grav)
    for b in items:
        R, offset, jac = mats[b.kind]
        pos = R@b.center + offset
        if hz:
            # Both animations include a stationary lead-in and final dwell.
            acceleration = np.diff(np.pad(pos, ((1, 1), (0, 0)), mode='edge'), n=2, axis=0)*hz**2
            Rt = R.transpose(0, 2, 1)
            W = np.gradient(R, axis=0)*hz@Rt
            W = .5*(W-W.transpose(0, 2, 1))
            omega = W[:, [2, 0, 1], [1, 2, 0]]
            # R'' R^T = skew(alpha) + skew(omega)^2. Keep the same
            # one-step second difference used for COM translation, even on
            # integer PWM plateaus. Two successive gradients would smooth it.
            Rdd = np.diff(np.pad(R, ((1, 1), (0, 0), (0, 0)), mode='edge'), n=2, axis=0)*hz**2
            A = Rdd@Rt
            A = .5*(A-A.transpose(0, 2, 1))
            alpha = A[:, [2, 0, 1], [1, 2, 0]]
            I = R@b.inertia@Rt
            H = (I@omega[:, :, None])[:, :, 0]
            dH = (I@alpha[:, :, None])[:, :, 0] + np.cross(omega, H)
        for j, (angular, origin) in jac.items():
            linear = dpos(b.kind, pos, angular, origin, q)
            grav[:, j] += GRAVITY*b.kg*linear[:, 2]
            if hz:
                dyn[:, j] += (linear*acceleration*b.kg + angular*dH).sum(axis=1)
    return grav, dyn


def tail_check(items):
    """Independent inertia check for a 1:1 parallel-crank drive at rest."""
    inertia = {}
    for b in items:
        if b.kind == 'tail_link':
            value = b.kg * (THROW*.001)**2
        elif b.kind in ('tail_input', 'tail'):
            r = b.center[:2] - (INPUT if b.kind=='tail_input' else TAIL)[:2]*.001
            value = b.inertia[2, 2] + b.kg*np.dot(r, r)
        else:
            continue
        inertia[b.kind] = float(inertia.get(b.kind, 0.) + value)
    # At t=0 this probe has zero velocity, unit angular acceleration.
    q = np.zeros((5,4))
    t = np.arange(-2, 3)/500.
    q[:,3] = np.degrees(.5*t**2)
    gravity, dynamic = torque(items, q, 500)
    assert np.max(np.abs(gravity[:, 3])) < 1.e-12
    predicted = sum(inertia.values())
    assert abs(predicted-dynamic[2,3]) < 1.e-11
    return dict(**inertia, total=predicted, unit_acceleration_Nm=float(dynamic[2, 3]))


def main():
    parts = merged()
    tracks = list(trajectories())
    sweep = np.array(list(product(range(-30, 31, 5), range(-15, 16, 5), range(-12, 13, 3), [0.])))
    report = dict(parts=len(parts), gravity_grid=len(sweep),
                  input_sha256={k: sha256(p.read_bytes()).hexdigest() for k, p in INPUTS.items()})
    checks, group_rows, metrics, traces = [], [], [], []
    for skin in ('print', 'felt'):
        items = bodies(parts, skin)
        report[skin+'_tail_kg_m2'] = tail_check(items)
        if skin == 'print':
            report['check'] = verify(parts, items)
        for b in items:
            checks.append(dict(skin=skin, name=b.name, motion=b.kind, basis=b.basis,
                               allowance_g=b.extra, total_g=b.kg*1000,
                               cg_x_mm=b.center[0]*1000, cg_y_mm=b.center[1]*1000, cg_z_mm=b.center[2]*1000))
        for label, groups in [('yaw_all', {'yaw', 'pitch', 'head', 'pinion_x', 'pinion_y'}),
                              ('pitch_out', {'pitch', 'head', 'pinion_y'}), ('roll_out', {'head'}),
                              ('pitch_drive', {'pinion_x'}), ('roll_drive', {'pinion_y'}),
                              ('tail_all', {'tail', 'tail_input', 'tail_link'}),
                              ('tail_out', {'tail'}), ('tail_drive', {'tail_input'}), ('link', {'tail_link'})]:
            members = [b for b in items if b.kind in groups]
            mass = sum(b.kg for b in members)
            center = sum(b.kg*b.center for b in members)*1000/mass
            group_rows.append(dict(skin=skin, set=label, pieces=len(members), moving_g=mass*1000,
                                  cg_x_mm=center[0], cg_y_mm=center[1], cg_z_mm=center[2]))
        envelope = np.abs(torque(items, sweep)[0]).max(axis=0)
        for source, action, hz, q in tracks:
            grav, dyn = torque(items, q, hz)
            total = grav+dyn
            g = np.abs(grav).max(axis=0)
            inertia = np.abs(dyn).max(axis=0)
            peak = np.abs(total).max(axis=0)
            design = MARGIN*(envelope + inertia + FRICTION)/(ETA*N)
            tracked = MARGIN*(peak + FRICTION)/(ETA*N)
            v = np.diff(q, axis=0)*hz
            accel = np.abs(np.diff(v, axis=0)*hz).max(axis=0)
            speed = np.abs(v).max(axis=0)
            assert np.all(g <= envelope + 1.e-8)
            if action == 'center':
                assert np.max(np.abs(dyn)) < 1.e-12
            for j, axis in enumerate(AXES):
                metrics.append(dict(skin=skin, source=source, action=action, axis=axis, hz=hz, samples=len(q),
                    abs_angle_deg=np.abs(q[:, j]).max(), joint_deg_s=speed[j], shaft_deg_s=speed[j]*N[j],
                    joint_deg_s2=accel[j], reduction=N[j], efficiency=ETA[j], gravity_Nm=g[j],
                    gravity_grid_Nm=envelope[j], dynamic_Nm=inertia[j], simultaneous_Nm=peak[j],
                    peak_time_s=np.abs(total[:, j]).argmax()/hz, shaft_trial_Nm=tracked[j],
                    shaft_screen_Nm=design[j], reference_Nm=REFERENCE, reference_over_screen=REFERENCE/design[j]))
            if action == 'greet':
                for i, ang in enumerate(q):
                    data = dict(skin=skin, source=source, sample=i, time_s=i/hz)
                    for j, axis in enumerate(AXES):
                        data[axis+'_deg'] = ang[j]
                        data[axis+'_gravity_Nm'] = grav[i, j]
                        data[axis+'_dynamic_Nm'] = dyn[i, j]
                        data[axis+'_shaft_trial_Nm'] = MARGIN*(abs(total[i, j])+FRICTION)/(ETA[j]*N[j])
                    traces.append(data)
    write('mass.csv', checks)
    write('sets.csv', group_rows)
    write('torque.csv', metrics)
    write('greet.csv', traces)
    report.update(torque_rows=len(metrics), greet_rows=len(traces))
    (HERE/'verified.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report)


if __name__ == '__main__':
    main()
