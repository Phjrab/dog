"""Y1 static interferences, insertion tools, tab capture and transformed bounds."""
from itertools import combinations
import csv
import sys
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
import numpy as np
import trimesh
from upgrade import HERE, V5, DRIVE, SADDLE, SPINE, TABS, SIDES, TAB_X, POST_X, POST_Y, upgrade
from frame import box, drill, solid, PIVOT, move
from validate import sweep
from module_checks import shell_parts
import eco
sys.path.insert(0,str(V5))
from revision.body.upgrade import upgrade as body
from revision.neck.upgrade import upgrade as neck, Input
from revision.tail.upgrade import upgrade as tail
from layout.check_bp import pair

def record(name,fields,rows):
    with (HERE/name).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(fields)
        w.writerows(rows)
    print(name,len(rows),flush=True)
    if name!='capture.csv':
        problems=[r for r in rows if r[-1]>.0001]
        if problems:
            raise ValueError(problems[:6])

def static(p,changed):
    all_rows=[]
    for a,b in combinations(p,2):
        if a in changed or b in changed:
            all_rows.append(['inside',a,b,*pair(p[a].m,p[b].m)])
    for mode in ('print','felt'):
        shell=shell_parts('B',mode)
        for n in ('body','intake','left','right'):
            shell['vent-'+n]=solid(trimesh.load_mesh(V5/'thermal/assembled'/f'{mode}-{n}.stl'))
        for a in changed:
            for b,m in shell.items():
                all_rows.append([mode,a,b,*pair(p[a].m,m)])
    record('static.csv',['scope','part','obstacle','gap_cap10_mm','overlap_mm3'],all_rows)

def capture(original,p):
    # Isolate tab retention. The dock, bearing, spine and other structures
    # are deliberately omitted so a false pass cannot come from a hard stop.
    rows=[]
    for label,g in [('E1',original),('Y1',p)]:
        fixed=[SADDLE,'Yaw_block_L','Yaw_block_R']
        for axis,d in [('z',-.2),('z',.2),('x',-.5),('x',.5),('y',-.5),('y',.5)]:
            vector=[d if i==axis else 0. for i in 'xyz']
            moved=g[DRIVE].m.translate(vector)
            overlap=[pair(moved,g[k].m)[1] for k in fixed]
            if label=='Y1' and sum(overlap)<=.0001:
                raise ValueError(('Unblocked position',axis,d))
            if label=='E1' and axis=='z' and sum(overlap)>.0001:
                raise ValueError(('Unexpected constraint',axis,d))
            rows.append([label,axis,d,*overlap,round(sum(overlap),7)])
    record('capture.csv',['revision','axis','shift_mm','saddle_overlap_mm3','left_overlap_mm3','right_overlap_mm3','sum_mm3'],rows)

def insertion(p):
    # Fit internal hardware and motor before fitting the bearing, dock and head.
    parts={k:q.m for k,q in p.items() if q.group=='fixed' and k!='Yaw_race'}
    rows=[]
    def sweep_check(tag,moving,omitted):
        for n,obj in parts.items():
            if n not in omitted:
                rows.append([tag,n,*pair(moving,obj)])
    bolts={k for k in p if k.startswith('Y1') and '_bolt_' in k}
    jaws={'Yaw_block_L','Yaw_block_R'}
    absent=bolts|jaws|{DRIVE}
    for suffix,s in SIDES:
        for end,y,toward in TABS:
            key='Y1_tab_nut_'+suffix+end
            # From the nearest open end by 5.2 mm. Filled thread is conservative.
            sweep_check(key,box(s*TAB_X,y+toward*2.6,142.6,4.,9.2,1.6).m,absent|{key})
        key='Y1_post_nut_'+suffix
        sweep_check(key,box(s*POST_X,POST_Y+4.1,146.4,5.,13.2,2.).m,absent|{key})
    for suffix,s in SIDES:
        x=s*POST_X
        key='Y1_post_bolt_'+suffix
        drive=drill(x,POST_Y,145.8,1.25,75.)+drill(x,POST_Y,153.8,2.5,67.)
        sweep_check(key,drive.m,absent)
        absent.remove(key)
    motor=box(0,-56.6,128.,12.,22.8,86.)+box(0,-56.6,147.5,12.,36.,62.5)+drill(0,-62,153.,3.3,66.)
    sweep_check('drop_motor_60',motor.m,absent)
    absent.remove(DRIVE)
    for suffix,s in SIDES:
        key='Yaw_block_'+suffix
        grip=box(s*9.075,-56.6,150.,5.45,35.4,62.3)
        for _,y,_ in TABS:
            grip=grip+box(s*6.65,y,150.,10.3,5.9,62.3)
        sweep_check(key,grip.m,absent)
        absent.remove(key)
    for suffix,s in SIDES:
        for end,y,_ in TABS:
            key='Y1_tab_bolt_'+suffix+end
            drive=drill(s*TAB_X,y,142.3,1.,79.)+drill(s*TAB_X,y,152.3,2.,69.)
            sweep_check(key,drive.m,absent)
            absent.remove(key)
    record('insertion.csv',['moving','obstacle','gap_cap10_mm','overlap_mm3'],rows)

def motion(p,changed):
    cases=list(sweep())
    rows=[]
    moving={k:(q.group,q.m,q) for k,q in p.items() if q.group in ('yaw','pitch','head')}
    for mode in ('print','felt'):
        shell=shell_parts('B',mode)
        for n in ('head','head-mount'):
            moving[mode+'-'+n]=('head',shell[n],None)
    for name,(group,mesh,part) in moving.items():
        def project(a,b,c,t):
            if isinstance(part,Input):
                return a,b,c if part.axis=='Y' else 0.
            return a,b if group!='yaw' else 0.,c if group=='head' else 0.
        angles=np.unique([project(*pose) for _,_,pose in cases],axis=0)
        frame=angles.copy()
        pts=mesh.to_mesh64().vert_properties[:,:3]
        vertices=pts[ConvexHull(pts).vertices]
        origin=PIVOT
        if isinstance(part,Input):
            if part.axis=='X':
                origin=np.array([0.,-62.,209.])
                inner=Rotation.from_euler('X',-4*frame[:,1,None],degrees=True)
                frame[:,1:]=0.
            else:
                origin=np.array([0.,-84.,207.])
                inner=Rotation.from_euler('Y',-2*frame[:,2,None],degrees=True)
                frame[:,2]=0.
        rot=Rotation.from_euler('ZXY',frame,degrees=True)
        trans=rot.apply(origin-PIVOT)+PIVOT
        matrices=((rot*inner) if isinstance(part,Input) else rot).as_matrix()
        bounds=[]
        for ax in range(3):
            values=np.einsum('ij,kj->ik',matrices[:,ax,:],vertices-origin)+trans[:,ax,None]
            bounds.append([values.min(axis=1),values.max(axis=1)])
        lo,hi=np.asarray(bounds).transpose((1,2,0))
        for k in changed:
            fixed=p[k].m
            b=fixed.bounding_box()
            gaps=np.maximum(lo-b[3:],np.asarray(b[:3])-hi).max(axis=1)
            test=np.flatnonzero(gaps<.0001)
            vol=0.
            for i in test:
                pose=angles[i]
                posed=part.posed(*pose) if part else move(mesh,PIVOT,*pose)
                vol=max(vol,abs((posed^fixed).volume()))
            rows.append([k,name,len(cases),len(angles),len(test),round(max(0.,gaps.min()),6),round(vol,7)])
    record('motion.csv',['fixed','moving','poses','unique','boolean_checks','aabb_lower_bound_mm','max_overlap_mm3'],rows)

def run():
    original=tail(neck(body(eco.merged('BP'))))
    p=upgrade(original)
    changed=[k for k,q in p.items() if original.get(k) is not q]
    assert all(p[k].group=='fixed' for k in changed)
    print('changed',len(changed),'integrated',len(p))
    for n in [DRIVE,'Yaw_race','C1_PWM_dock','H1_release_1','H1_release_2']:
        assert original[n] is p[n]
    capture(original,p)
    insertion(p)
    static(p,changed)
    motion(p,changed)
if __name__=='__main__':
    run()
