"""Round-trip wall samples before intentional openings, in world mm."""
import csv
import numpy as np
import trimesh
from build import HERE,body_layers,head_layers,tail_layers,to_tri

def evaluate():
    checks=[]
    for name,factory,thick in [('body',body_layers,1.6),('head',head_layers,1.2),('tail',tail_layers,1.2)]:
        volumes=factory()
        for kind,outside,inside in [('print',0,-thick),('felt',-2.5,-3.7)]:
            outer,inner=to_tri(volumes[outside]),to_tri(volumes[inside])
            samples=[]
            for ref,target in ((outer,inner),(inner,outer)):
                # 4,096 vertices distributed in native order and the same number of facet centres.
                for points in (ref.vertices,ref.triangles_center):
                    chosen=points[np.linspace(0,len(points)-1,4096,dtype=int)]
                    for pts in np.array_split(chosen,8):
                        _,d,_=trimesh.proximity.closest_point(target,pts)
                        samples.extend(d)
            row=[kind,name,round(outside-inside,3),len(samples),*np.round(np.percentile(samples,[0,5,50,95,100]),4)]
            checks.append(row)
            print(*row,flush=True)
    with (HERE/'wall-samples.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['variant','part','target_mm','samples','min_mm','p05_mm','median_mm','p95_mm','max_mm'])
        w.writerows(checks)

if __name__=='__main__':
    evaluate()
