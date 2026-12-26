"""Check drive sockets against both V5 chassis and body covers on the joint grid."""
import csv
import itertools

import trimesh
from mounts import OUT, HERE, assembly, solid, PIVOT, TAIL, move


def delta(a,b,limit=3.0):
    # Broad-phase gaps are conservative lower bounds for Euclidean distances.
    aa=a.bounding_box()
    bb=b.bounding_box()
    if max(max(bb[k]-aa[k+3],aa[k]-bb[k+3]) for k in range(3))>=limit:
        return limit,0.
    return a.min_gap(b,limit), abs((a^b).volume())


def poses(part):
    if part=='head':
        angles=itertools.product(range(-30,31,5),range(-15,16,5),range(-12,13,3))
        for i,(a,b,c) in enumerate(angles,1):
            yield 'grid',i,a,b,c,0.
    else:
        for i,w in enumerate(range(-18,19),1):
            yield 'grid',i,0.,0.,0.,w
    with (HERE.parent/'motion/greeting-poses.csv').open() as f:
        for row in csv.DictReader(f):
            yield 'animation',row['frame'],*(float(row[k+'_deg']) for k in ('yaw','pitch','roll','wag'))


def run():
    frames={v:assembly(v) for v in ('A','B')}
    results=[]
    def read(name):
        return solid(trimesh.load_mesh(OUT/f'{mode}-{name}.stl'))
    for mode in ('print','felt'):
        body=read('body')
        for part,pivot in [('head',PIVOT), ('tail',TAIL)]:
            boss=read(part+'-mount')
            cache={}
            for test,step,a,b,c,w in poses(part):
                turn=(a,b,c) if part=='head' else (w,0.,0.)
                moved=move(boss,pivot,*turn)
                bgap,bvol=delta(moved,body)
                for variant,frame in frames.items():
                    closest=bgap
                    nearest='body'
                    total=bvol
                    for name,p in frame.items():
                        if p.group==part:
                            # Paired components are rigidly co-moving in the analysis.
                            key=(variant,name)
                            if key not in cache:
                                cache[key]=delta(boss,p.m)
                            gap,vol=cache[key]
                        elif p.group=='pitch' and part=='head':
                            key=(variant,name,c)
                            if key not in cache:
                                cache[key]=delta(move(boss,pivot,0,0,c),p.m)
                            gap,vol=cache[key]
                        elif p.group=='yaw' and part=='head':
                            key=(variant,name,b,c)
                            if key not in cache:
                                cache[key]=delta(move(boss,pivot,0,b,c),p.m)
                            gap,vol=cache[key]
                        else:
                            gap,vol=delta(moved,p.posed(a,b,c,w))
                        if gap < closest:
                            nearest,closest=name,gap
                        total+=vol
                    results.append((mode,part,variant,test,step,a,b,c,w,len(frame)+1,nearest,round(closest,5),round(total,6)))
            group=[r for r in results if r[:2]==(mode,part)]
            print(mode,part,len(group),min(r[-2] for r in group),max(r[-1] for r in group),flush=True)
    with (HERE/'mount-motion.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['variant','socket','frame','test','sample','yaw_deg','pitch_deg','roll_deg','wag_deg','pairs','nearest','min_gap_capped_at_3_mm','intersection_mm3'])
        w.writerows(results)
    if any(r[-2]<=0 or r[-1]>1e-5 for r in results):
        raise ValueError('Motion overlap')

if __name__=='__main__':
    run()
