"""Validate the corner keep-outs and legacy bolt axes with the original OEM STEP.
Only tabular verification results are written to the repo. No vendor CAD is copied.
"""
import csv
import hashlib
import json
import sys
from itertools import product
from pathlib import Path
import numpy as np
from upgrade import HERE,V5,EDGE_WINDOWS,sidebox,upgrade,drill,BOARD
import eco
from vendor import shapes,bounds,TopAbs_SOLID,STEPControl_Reader
from export import cad,volume,BRepAlgoAPI_Common,IFSelect_RetDone
from OCP.gp import gp_Vec,gp_Trsf
from OCP.TopLoc import TopLoc_Location

def load(path):
    ref=json.loads((V5/'thermal/oem/measurements.json').read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest()!=ref['sha256']:
        raise ValueError('Unexpected vendor revision. Check mounting datums first.')
    reader=STEPControl_Reader()
    if reader.ReadFile(str(path))!=IFSelect_RetDone or not reader.TransferRoots():
        raise ValueError(path)
    transform=gp_Trsf()
    transform.SetTranslation(gp_Vec(-46.,-9.,58.4))
    board=reader.OneShape().Moved(TopLoc_Location(transform))
    solids=list(shapes(board,TopAbs_SOLID))
    if len(solids)!=1393:
        raise ValueError(len(solids))
    print('Loaded 1,393 OEM solids',flush=True)
    boxes=np.array([bounds(s) for s in solids])
    return solids,boxes

def run(path):
    solids,boxes=load(path)
    source=eco.merged('BP')
    revised=upgrade(source)
    rows=[]
    def evaluate(group,name,shape):
        query=cad(shape)
        limit=np.array(bounds(query))
        # vendor.bounds is rounded to 0.0001 mm. Enlarge the broad phase.
        indices=np.where(((boxes[:,:3]<=limit[3:]+.001)&(boxes[:,3:]>=limit[:3]-.001)).all(1))[0]
        hits=[]
        for i in indices:
            c=BRepAlgoAPI_Common(query,solids[i])
            if not c.IsDone():
                raise ValueError((name,i+1))
            overlap=abs(volume(c.Shape()))
            if overlap>.0001:
                hits.append((int(i+1),overlap))
        rows.append((group,name,len(boxes),len(indices),len(hits),
                     '|'.join(str(i) for i,_ in hits),round(sum(v for _,v in hits),7)))
        print(rows[-1],flush=True)
        if group=='old_probe':
            if 1267 not in {i for i,_ in hits}:raise ValueError('Expected guard')
        elif hits:
            raise ValueError((name,hits))
    for x,y in product((-46.,46.),(-9.,49.)):
        evaluate('old_probe',f'x{x:+g}_y{y:+g}',drill(x,y,53.5,1.25,7.5))
    for side,(name,x,y1,y2) in product((-1,1),EDGE_WINDOWS):
        evaluate('guard_corner',('L' if side<0 else 'R')+name,sidebox(side,x,53.,y1,y2,60.05,91.))
    for name,p in revised.items():
        if name!=BOARD and p is not source.get(name):
            evaluate('new_part',name,p.shape)
    with (HERE/'oem-check.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['test','feature','oem_solids','candidate_boxes','positive_intersections','oem_solid_ids','sum_of_common_mm3'])
        w.writerows(rows)

if __name__=='__main__':
    run(Path(sys.argv[1]))
