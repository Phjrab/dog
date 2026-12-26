"""Reopen assembled STLs. Independent triangle-distance and intersection checks."""
import csv
import itertools

import trimesh

from build import PIVOT, TAIL, HERE, OUT, solid, move, cyl, chain

def measures(fixed, moving):
    gap = fixed.min_gap(moving, 6.)
    overlap = (fixed ^ moving).volume()
    if overlap < -1.e-5:
        raise ValueError('Negative overlap')
    return round(gap, 5), round(overlap, 6)

def evaluate(mode):
    s = {}
    for name in ('head', 'tail', 'body'):
        mesh = trimesh.load_mesh(OUT/(mode+'-'+name+'.stl'))
        if not mesh.is_volume or mesh.body_count!=1:
            raise ValueError(name+' is not a single volume')
        s[name] = solid(mesh)
    result=[]
    def add(kind, seq, ang, part, pivot):
        moved=move(s[part],pivot,*ang)
        gap,vol=measures(s['body'],moved)
        result.append([mode,kind,seq,part,*ang,gap,vol])
    for i,angles in enumerate(itertools.product(range(-30,31,5), range(-15,16,5),range(-12,13,3)),1):
        add('grid',i,angles,'head',PIVOT)
    for i,a in enumerate(range(-18,19),1):
        add('grid',i,(a,0,0),'tail',TAIL)
    path=HERE.parent/'motion/greeting-poses.csv'
    if not path.is_file():
        raise FileNotFoundError(path)
    with path.open() as f:
        for row in csv.DictReader(f):
            a,b,c,w=[float(row[k+'_deg']) for k in ('yaw','pitch','roll','wag')]
            add('animation',row['frame'],(a,b,c),'head',PIVOT)
            add('animation',row['frame'],(w,0,0),'tail',TAIL)
    for name,part,tool in [
        ('rod6','body',chain([(42.2,84.9,58.),(52.,124.,58.)],3.)),
        ('jack12','body',cyl([0,112.,58.],1,6.,64.,64)),
        ('eye14','head',cyl([27.6,-128.,239.15],1,7.,54.,76))
    ]:
        result.append([mode,name,0,part,0,0,0,*measures(s[part],tool)])
    for (kind,part),rows in itertools.groupby(result,key=lambda row:(row[1],row[3])):
        rows=list(rows)
        if kind!='animation' or int(rows[0][2])==1:
            same=[r for r in result if (r[1],r[3])==(kind,part)]
            print(mode,kind,part,len(same),min(r[-2] for r in same),max(r[-1] for r in same),flush=True)
    return result

if __name__ == '__main__':
    results=[]
    for variant in ['print','felt']:
        results+=evaluate(variant)
    with (HERE/'motion-checks.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['variant','test','pose','part','yaw_or_wag_deg','pitch_deg','roll_deg','gap_capped_at_6_mm','intersection_mm3'])
        w.writerows(results)
    if any(row[-2]<=.0 or row[-1]>1e-5 for row in results):
        raise ValueError("Interference or zero clearance")
