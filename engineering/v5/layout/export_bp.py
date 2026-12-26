"""B-prime and hypothetical 16 mm option. Export analytic solids and round-trip STEP."""
from __future__ import annotations
import csv
import io
from itertools import combinations
from pathlib import Path
import sys
import zipfile

import numpy as np
import trimesh

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'design'))
import bprime
from frame import to_tri
from export import build,bounds,volume,save_step,BRepAlgoAPI_Common,COLORS


def save_variant(v,stats,checks):
    groups=bprime.modules_for(v)
    parts={}
    stage=trimesh.Scene()
    for key,items in groups.items():
        for name,p in items.items():
            print(v,key,name,flush=True)
            s=parts[name]=build(p)
            stats.writerow([v,key,name,p.kind,p.group,*[round(float(t),6) for t in bounds(s)],
                            round(volume(s),6),round(p.m.volume(),6)])
            t=to_tri(p.m)
            t.visual.face_colors=[*bytes.fromhex(COLORS[p.kind]),255]
            t.apply_transform(np.array([[.001,0,0,0],[0,0,.001,0],[0,-.001,0,0],[0,0,0,1]]))
            tag=key+' - '+name
            stage.add_geometry(t,node_name=tag,geom_name=tag)
    path=HERE/f'M1-{v}.glb'
    stage.export(path)
    if len(trimesh.load_scene(path).geometry)!=len(parts):
        raise ValueError(path)
    reloaded=save_step(HERE/f'M1-{v}.step',parts)
    if v=='BP':
        c1=groups['C1']
        save_step(HERE/'C1-BP.step',{k:parts[k] for k in c1})
        structure={k:parts[k] for k,p in c1.items() if p.kind=='frame'}
        save_step(HERE/'C1-BP-frame.step',structure)
        with zipfile.ZipFile(HERE/'C1-BP-frame-stl.zip','w',zipfile.ZIP_DEFLATED) as z:
            for k in structure:
                raw=to_tri(c1[k].m).export(file_type='stl')
                read=trimesh.load_mesh(io.BytesIO(raw),file_type='stl')
                if not read.is_volume or read.body_count!=1:
                    raise ValueError((k,read.body_count))
                z.writestr(f'{k}.stl',raw)
    for (a,m),(b,n) in combinations(zip(parts,reloaded),2):
        common=BRepAlgoAPI_Common(m,n)
        if not common.IsDone():
            raise ValueError((a,b,'OCC common failed'))
        overlap=abs(volume(common.Shape()))
        checks.writerow([v,a,b,round(overlap,8)])
        if overlap>.0001:
            raise ValueError((a,b,overlap))
    print('verified',v,len(parts),flush=True)

def main():
    with (HERE/'catalog.csv').open('w',newline='') as a,(HERE/'step-intersections.csv').open('w',newline='') as b:
        stats=csv.writer(a,lineterminator='\n')
        checks=csv.writer(b,lineterminator='\n')
        stats.writerow(['body','module','item','category','joint','min_x','min_y','min_z','max_x','max_y','max_z',
                        'step_mm3','mesh_mm3'])
        checks.writerow(['body','first_part','second_part','common_mm3'])
        for v in ('BP','THIN16'):
            save_variant(v,stats,checks)

if __name__=='__main__':
    main()
