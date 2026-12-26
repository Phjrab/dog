"""Kinematic removal after unplugging and taking off external shells. Move one set of parts at a time.
Each complete stage ends with off-model removal. No screw unthreading or flexible retention model.
"""
from interfaces import *
from validate import pair,EPS,source
OUT=MDIR
def removal(v,w):
    groups=modules_for(v)
    initial=merged(v)
    installed=initial.copy()
    def named(prefix):return [k for k in installed if k.startswith(prefix)]
    def travel(stage,names,direction,length):
        axis=np.array(direction)
        moving=[installed.pop(k) for k in names]
        assert moving
        # Sweep cannot leave endpoint hull; exclude pairs separated at all positions by AABB.
        def bounds(p):
            box=np.array(p.m.bounding_box())
            return box[:3],box[3:]
        for p in moving:
            lo,hi=bounds(p)
            tip=length*axis
            L=np.minimum(lo,lo+tip);H=np.maximum(hi,hi+tip)
            for q in installed.values():
                a,b=bounds(q)
                if np.any(H<a) or np.any(L>b):continue
                samples=np.r_[np.arange(0,min(24,length),.5),np.arange(24,length,2),length]
                max_u=0.;near=4.;hit=0.
                for step in samples:
                    if np.any(hi+axis*step<a) or np.any(lo+axis*step>b):continue
                    gap,u=pair(p.m.translate(step*axis),q.m)
                    near=min(near,gap)
                    if u>max_u:max_u=u;hit=step
                row=[v,stage,p.name,q.name,*direction,length,round(near,5),round(max_u,6),hit]
                w.writerow(row)
                if max_u>EPS:print('FAIL',row,flush=True)
    travel(1,named('H1_release_'),[0,-1,0],85)
    travel(2,[k for k in groups['H1'] if k in installed],[0,0,1],125)
    travel(3,named('T1_bolt_'),[0,1,0],85)
    travel(4,[k for k in groups['T1'] if k in installed],[0,1,0],180)
    travel(5,named('C1_shoe_bolt_'),[0,0,1],120)
    travel(6,named('C1_tail_dock_')+named('C1_tail_insert_'),[0,1,0],180)
    # Explicitly remove the power plug as a prerequisite for the slide-out test.
    del installed['DC_elbow']
    travel(7,['Orin_Nano_P3766'],[0,1,0],180)
    # Independent exact translation envelope for the box-shaped board including all remaining brackets.
    b=initial['Orin_Nano_P3766'].m.bounding_box()
    d=np.subtract(b[3:],b[:3]);d[1]+=180
    swept=block(np.array(b[:3])+d/2,d)
    for name,p in installed.items():
        gap,x=pair(swept,p.m);w.writerow([v,8,'Orin_swept_box',name,0,1,0,180,round(gap,5),round(x,6),''])
        assert x<EPS,(v,name,x)
    # New fixed module parts that must be inside the nominal reference surface.
    body=source('body')
    for n,p in initial.items():
        if p.group!='fixed' or p.kind=='wiring':continue
        x=(p.m-body).volume()
        assert x<EPS,(v,n,x)
    print('Completed',v,flush=True)
if __name__=='__main__':
    with (OUT/'release.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['body','stage','moving','fixed','dx','dy','dz','length_mm','min_gap4_mm','max_overlap_mm3','worst_travel_mm'])
        for v in 'AB':removal(v,w)
    rows=list(csv.DictReader((OUT/'release.csv').open()))
    assert not any(float(r['max_overlap_mm3'])>EPS for r in rows)
