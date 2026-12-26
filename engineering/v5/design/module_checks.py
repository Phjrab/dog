"""Check the new module parts in each body including pins, sleeves, adapter meshes and all sampled poses.
Use distances capped at 4 mm. The V5 baseline CSV is reused only for pairs unchanged by this assembly.
"""
from interfaces import *
from validate import pair,EPS,CAP,sweep,skins,rel
import hashlib
import time
def rollmat(m,k,a):
    x,y,z,t=a
    if k=='tail':return move(m,TAIL,t)
    if k=='head':return move(m,PIVOT,x,y,z)
    return m
def shell_parts(v,mode):
    e=skins(mode)
    for lbl,k in [('tail-mount','tail'),('head-mount','head'),('pads','body')]:
        file=ROOT/'shell'/'assembled'/(f'{v}-{mode}-pads.stl' if lbl=='pads' else f'{mode}-{lbl}.stl')
        e[lbl]=solid(trimesh.load_mesh(file))
    return e
def check():
    since=time.monotonic()
    with (MDIR/'module-pairs.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['body','type','part1','part2','gap4_mm','max_overlap_mm3','evaluated','nearest_pose'])
        fails=[]
        for v in 'AB':
            ps=merged(v)
            old=assembly(v)
            changed=[p for p in ps.values() if p.name not in old]
            print(v,len(changed),'changed or added',flush=True)
            for n in set(ps)&set(old):
                assert ps[n].group==old[n].group and (ps[n].m-old[n].m).volume()<EPS and (old[n].m-ps[n].m).volume()<EPS
            angles=[(str(kind)+'_'+str(i),a) for kind,i,a in sweep()]
            def analyze(label,p,q,g,fun):
                # Compare in the frame of p. New parts belong to fixed or yaw, never a downstream joint.
                rec=[CAP+1,0,0,None];seen=set()
                for pose,a in angles:
                    x,y,z,t=a
                    if p.group==g:config=()
                    elif p.group=='yaw' and g not in ('tail','fixed'):config=(y,z if g=='head' else 0.)
                    else:config=(x if p.group=='yaw' or g in ('yaw','pitch','head') else 0.,y if g in ('pitch','head') else 0.,z if g=='head' else 0.,t if g=='tail' else 0.)
                    if config in seen:continue
                    seen.add(config)
                    gap,u=fun(a)
                    if gap<rec[0]:rec[0]=gap;rec[3]=pose
                    rec[1]=max(rec[1],u);rec[2]+=1
                    if not config:break
                row=[v,label,p.name,q,round(rec[0],6),round(rec[1],6),*rec[2:]]
                w.writerow(row)
                if rec[1]>EPS:fails.append(row);print('COLLISION',row,flush=True)
            for p in changed:
                for q in ps.values():
                    if q.name==p.name or q in changed and q.name<p.name:continue
                    analyze('internal',p,q.name,q.group,lambda a:pair(p.posed(*a),q.posed(*a)))
            print(v,'internal done',round(time.monotonic()-since,1),flush=True)
            for mode in ('print','felt'):
                e=shell_parts(v,mode)
                for p in changed:
                    for name,m in e.items():
                        target='body' if name=='pads' else name.split('-')[0]
                        # C1 deck, H1 pins and yoke are always below head bracket/optics, specified by exact surfaces.
                        group='fixed' if target=='body' else target
                        def measure(a):
                            obj=rel(p,p.posed(*a),a,target)
                            l,r=obj.bounding_box(),m.bounding_box()
                            if any(l[i+3]+CAP<r[i] or l[i]-CAP>r[i+3] for i in range(3)):return CAP,0.
                            return pair(m,obj)
                        analyze(mode,p,name,group,measure)
                print(v,mode,round(time.monotonic()-since,1),flush=True)
                f.flush()
    if fails:raise ValueError(fails)
if __name__=='__main__':check()
