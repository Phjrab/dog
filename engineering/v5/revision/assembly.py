"""E1-BP-R2. Assemble the four reviewed updates without altering the reference BP."""
from pathlib import Path
import sys
import itertools
import csv

HERE = Path(__file__).resolve().parent
V5 = HERE.parent
sys.path[:0] = [str(V5), str(V5/'design')]
import eco
from revision.body.upgrade import upgrade as tray
from revision.neck.upgrade import upgrade as neck, Input, build
from revision.tail.upgrade import upgrade as wag, translation, INPUT
from frame import np, to_tri, trimesh
from export import save_step, bounds, volume, BRepAlgoAPI_Common, COLORS


def modules_for(v='BP'):
    if v != 'BP':
        raise ValueError('R2 uses E1-BP only')
    from revision.yaw.upgrade import upgrade as yaw
    base = eco.modules_for('BP')
    owner = {n:code for code,parts in base.items() for n in parts}
    parts = {n:p for group in base.values() for n,p in group.items()}
    for code, fn in [('C1', tray), ('H1', neck), ('T1', wag), ('C1', yaw)]:
        revised = fn(parts)
        for n in revised.keys()-parts.keys():
            owner[n] = code
        parts = revised
    return {code:{n:p for n,p in parts.items() if owner[n]==code} for code in base}


def merged():
    return {name:part for group in modules_for().values() for name,part in group.items()}


def group(p):
    if isinstance(p,Input):
        return 'pinion_x' if p.axis=='X' else 'pinion_y'
    return p.group


def run():
    groups = modules_for()
    models = {}
    scene = trimesh.Scene()
    with (HERE/'parts.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['module','name','kind','kinematic_group','x0','y0','z0','x1','y1','z1','volume_mm3'])
        for code,parts in groups.items():
            for n,p in parts.items():
                s = models[n] = build(p)
                w.writerow([code,n,p.kind,group(p),*bounds(s),round(volume(s),6)])
                mesh = to_tri(p.m)
                assert mesh.is_volume and mesh.body_count == 1, n
                mesh.visual.face_colors = [*bytes.fromhex(COLORS[p.kind]),255]
                mesh.apply_transform(np.array([[.001,0,0,0],[0,0,.001,0],[0,-.001,0,0],[0,0,0,1]]))
                scene.add_geometry(mesh, node_name=code+' '+n, geom_name=n)
    scene.export(HERE/'E1-BP-R2.glb')
    assert len(trimesh.load_scene(HERE/'E1-BP-R2.glb').geometry)==len(models)
    reread = save_step(HERE/'E1-BP-R2.step',models)
    for code in ('C1','H1','T1'):
        save_step(HERE/(code+'-R2.step'),{n:models[n] for n in groups[code]})
    b = [bounds(s) for s in reread]
    names = list(models)
    tests=0
    with (HERE/'neutral.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['a','b','check','overlap_mm3'])
        for i,j in itertools.combinations(range(len(names)),2):
            u,v = b[i],b[j]
            if any(u[k]>v[k+3]+.001 or v[k]>u[k+3]+.001 for k in range(3)):
                w.writerow([names[i],names[j],'bounds',0])
                continue
            tests += 1
            op=BRepAlgoAPI_Common(reread[i],reread[j])
            assert op.IsDone()
            vol = abs(volume(op.Shape()))
            w.writerow([names[i],names[j],'BRep',round(vol,8)])
            assert vol < .0001, (names[i],names[j],vol)
    print('R2 assemblies verified', {k:len(d) for k,d in groups.items()}, len(names),'solids',tests,'BRep pairs')


if __name__ == '__main__':
    run()
