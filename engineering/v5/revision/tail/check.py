"""T1 parallel linkage, neutral STEP and arc checks, assembly coordinates in mm."""
import csv
import itertools
import sys
import math
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from revision.tail.upgrade import upgrade, INPUT, OUTPUT, translation, THROW, V5
from revision.body.upgrade import upgrade as body
import eco
from frame import solid, trimesh, to_tri, move
from export import build, save_step, volume, BRepAlgoAPI_Common
from module_checks import shell_parts
from validate import pair
import numpy as np


def run():
    base=body(eco.merged('BP'))
    ps=upgrade(base)
    names=set(eco.modules_for('BP')['T1'])|set(ps).difference(base)
    group={k:p for k,p in ps.items() if k in names}
    models={k:build(p) for k,p in group.items()}
    check=save_step(HERE/'T1-R.step',models)
    print('tail',len(check),'solids',flush=True)
    with ZipFile(HERE/'T1-R-stl.zip','w',compression=ZIP_DEFLATED) as z:
        for n,p in group.items():
            if p.kind=='drive':continue
            m=to_tri(p.m)
            assert m.body_count==1 and m.is_volume,n
            z.writestr(n+'.stl',m.export(file_type='stl'))
    for a,b in itertools.combinations(check,2):
        op=BRepAlgoAPI_Common(a,b)
        assert op.IsDone() and abs(volume(op.Shape()))<.0001
    extra={}
    for mode in ('print','felt'):
        skin=shell_parts('B',mode)
        for n in ('body','tail','tail-mount','pads'):
            extra[mode+'-'+n]=(skin[n],n.startswith('tail'))
        for n in ('intake','left','right'):
            key=mode+'-'+n
            extra[key]=(solid(trimesh.load_mesh(V5/'thermal/assembled'/(key+'.stl'))),False)
    pairs=[(k,j) for k,j in itertools.combinations(ps,2) if (k in names or j in names) and
           min(ps[k].m.bounding_box()[4],ps[j].m.bounding_box()[4])>=45]
    pairs.extend((k,j) for k in group for j in extra)
    rows={}
    with (HERE/'travel.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['wag_deg','input_x','input_y','follower_x','follower_y','pin_spacing_mm','min_transmission_angle_deg'])
        for t in np.linspace(-18.,18.,145):
            dx=translation(t)
            a,b=(q[:2]+dx[:2]-[THROW,0] for q in (INPUT,OUTPUT))
            arm=a-INPUT[:2]
            c=np.dot(arm,b-a)/np.linalg.norm(arm)/np.linalg.norm(b-a)
            assert abs(np.linalg.norm(b-a)-math.hypot(10.,48.))<1e-9
            w.writerow([t,*a.round(5),*b.round(5),round(np.linalg.norm(b-a),6),round(math.degrees(math.acos(abs(c))),4)])
            posed={n:p.posed(t=t) for n,p in group.items()}
            for k,j in pairs:
                if j in extra:
                    p=posed[k]
                    q,rotate=extra[j]
                    if rotate:p=move(p,OUTPUT,-t)
                else:
                    p=posed[k] if k in posed else ps[k].m
                    q=posed[j] if j in posed else ps[j].m
                    if k not in posed and ps[k].group!='fixed' or j not in posed and ps[j].group!='fixed':
                        continue
                    if ps[k].group==ps[j].group and t!=0:continue
                u,v=p.bounding_box(),q.bounding_box()
                if any(u[i]>v[i+3]+4 or v[i]>u[i+3]+4 for i in range(3)):
                    gap,vol=4.,0.
                else:gap,vol=pair(p,q)
                r=rows.setdefault((k,j),[0,5.,0.,0.,0.])
                r[0]+=1
                if gap<r[1]:r[1],r[2]=gap,t
                if vol>r[3]:r[3],r[4]=vol,t
    with (HERE/'clearance.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['first','second','samples','min_cap4_mm','nearest_deg','overlap_mm3','worst_deg'])
        for key,r in rows.items():w.writerow([*key,r[0],round(r[1],5),r[2],round(r[3],6),r[4]])
    failures=[(k,r) for k,r in rows.items() if r[3]>.0001]
    print(len(rows),sum(r[0] for r in rows.values()),'checks',failures,flush=True)
    assert not failures


if __name__=='__main__':run()
