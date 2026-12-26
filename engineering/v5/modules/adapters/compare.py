"""Audit the two generated examples using re-opened STLs, independent of the CAD cache."""
import csv
import hashlib
import io
from itertools import product
import json
import zipfile

import numpy as np
import trimesh

from regenerate import HERE, ROOT, PARTS, read_mesh, solid, write_table, difference, contact_specs
from geometry import move, PIVOT, TAIL

R=HERE/'results'
OLD='maltese'
NEW='wide-x104'


def read_skin(name):
    with zipfile.ZipFile(R/name/'reference-shells.zip') as z:
        if z.testzip():
            raise ValueError('Corrupt package')
        return {k:solid(trimesh.load_mesh(io.BytesIO(z.read(k+'.stl')),file_type='stl'))
                for k in PARTS}


def audit():
    with (R/'fit.csv').open() as f:
        summary=list(csv.DictReader(f))
    with (R/'checks.csv').open() as f:
        checks=list(csv.DictReader(f))
    run=json.loads((R/'run.json').read_text())
    if len(summary)!=20 or len(checks)!=run['pair_checks'] or any(float(row['intersection_mm3']) for row in checks):
        raise ValueError('Missing or invalid production fit data')
    with (R/'common.csv').open() as f:
        names=list(csv.DictReader(f))
    target=read_skin(NEW)
    comparisons=[]
    for rec in names:
        name,kind=rec['adapter'],rec['module']
        f=R/'common'/(name+'.stl')
        if hashlib.sha256(f.read_bytes()).hexdigest()!=rec['sha256']:
            raise ValueError(name+' changed')
        core=read_mesh(f)
        joint={}
        for profile in (OLD,NEW):
            data=R/profile
            joint[profile]=read_mesh(data/'joined'/(name+'.stl'))
            patch=read_mesh(data/'custom'/(name+'.stl'))
            residual=difference(core+patch,joint[profile])
            if residual>.002:
                raise ValueError((name,'Rebuilt STL mismatch',residual))
            with zipfile.ZipFile(data/'printable.zip') as z:
                obj=trimesh.load_mesh(io.BytesIO(z.read(name+'.stl')),file_type='stl')
                if not obj.is_volume or obj.body_count!=1 or abs(obj.volume-joint[profile].volume())>.03:
                    raise ValueError((profile,name,'Invalid STL'))
        baseline=joint[OLD]
        current=joint[NEW]
        before=abs((baseline^target[kind]).volume())
        after=abs((current^target[kind]).volume())
        row=next(r for r in summary if r['profile']==NEW and r['adapter']==name)
        if float(row['shared_change_mm3'])>0 or float(row['custom_change_mm3'])<=0:
            raise ValueError(f'{name} incorrect partition')
        if after>1e-5:
            raise ValueError(f'{name} failed refit')
        comparisons.append([name,kind,round(before,6),round(after,6),
                            round(baseline.min_gap(target[kind],6.),6),
                            round(current.min_gap(target[kind],6.),6)])
    print('Old pads in wide envelope, number of intersections',sum(p[2]>0 for p in comparisons))
    write_table(R/'reuse.csv',['adapter','module','old_on_wide_overlap_mm3','refitted_overlap_mm3',
                              'old_on_wide_gap_cap6_mm','refitted_gap_cap6_mm'],comparisons)
    return target


def motion(target):
    cases=[('grid','head',i,y,p,r) for i,(y,p,r) in
           enumerate(product((-30,0,30),(-15,0,15),(-12,0,12)),1)]
    cases.extend(('grid','tail',i,a,0.,0.) for i,a in enumerate(range(-18,19),1))
    with (ROOT/'motion'/'greeting-poses.csv').open() as f:
        for row in csv.DictReader(f):
            a,b,c,w=[float(row[k+'_deg']) for k in ('yaw','pitch','roll','wag')]
            cases.append(('greeting','head',row['frame'],a,b,c))
            cases.append(('greeting','tail',row['frame'],w,0.,0.))
    poses=[]
    for label,kind,k,a,b,c in cases:
        pose=move(target[kind],PIVOT if kind=='head' else TAIL,a,b,c)
        gap=target['body'].min_gap(pose,6.)
        overlap=abs((pose^target['body']).volume())
        poses.append([label,kind,k,a,b,c,round(gap,5),round(overlap,6)])
    write_table(R/'wide-motion.csv',['test','module','sample','yaw_or_wag_deg','pitch_deg','roll_deg',
                                     'gap_cap6_mm','overlap_mm3'],poses)
    for label,kind in product(('grid','greeting'),('head','tail')):
        rows=[p for p in poses if p[:2]==[label,kind]]
        print(label,kind,len(rows),'gap',min(p[-2] for p in rows),'overlap',max(p[-1] for p in rows))
    if any(p[-2]<=0 or p[-1]>1e-5 for p in poses):
        raise ValueError('Motion overlap')

if __name__=='__main__':
    motion(audit())
