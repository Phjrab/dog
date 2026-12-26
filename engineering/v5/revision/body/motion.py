"""Sample the V5 motion set against revised stationary hardware only."""
import csv
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.spatial import ConvexHull
from upgrade import HERE, V5, BOARD, upgrade
from frame import PIVOT, TAIL, move
from validate import sweep
from module_checks import shell_parts
import eco

def test_motion(revised,changed,output):
    cases=list(sweep())
    rotating={n:(p.group,p.m) for n,p in revised.items() if p.group!='fixed'}
    for mode in ('print','felt'):
        shell=shell_parts('B',mode)
        for n in ('head','head-mount','tail','tail-mount'):
            rotating[mode+'-'+n]=(n.split('-')[0],shell[n])
    rows=[]
    for name,(axis,shape) in rotating.items():
        pivot=TAIL if axis=='tail' else PIVOT
        def pose(a,b,c,t):
            if axis=='tail':
                return t,0.,0.
            return a,b if axis!='yaw' else 0.,c if axis=='head' else 0.
        orientations=np.unique([pose(*ang) for _,_,ang in cases],axis=0)
        pts=shape.to_mesh64().vert_properties[:,:3]
        verts=pts[ConvexHull(pts).vertices]-pivot
        matrices=Rotation.from_euler('ZXY',orientations,degrees=True).as_matrix()
        limits=[]
        for axis_id in range(3):
            values=np.einsum('ij,kj->ik',matrices[:,axis_id,:],verts)+pivot[axis_id]
            limits.append([values.min(axis=1),values.max(axis=1)])
        mins,maxes=np.asarray(limits).transpose((1,2,0))
        for k in changed:
            if revised[k].group!='fixed':
                raise ValueError(k)
            station=revised[k].m
            bb=station.bounding_box()
            distances=np.maximum(mins-bb[3:],np.array(bb[:3])-maxes).max(axis=1)
            candidates=np.flatnonzero(distances<=.0001)
            maximum=0.
            for i in candidates:
                moved=move(shape,pivot,*orientations[i])
                maximum=max(maximum,abs((moved^station).volume()))
            rows.append([k,name,axis,len(cases),len(orientations),len(candidates),round(maximum,7)])
            if maximum>.0001:
                raise ValueError(rows[-1])
    with output.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['stationary','moving','axis_group','pose_samples','unique_relative_poses',
                    'overlapping_bounds_checked_by_boolean','maximum_overlap_mm3'])
        w.writerows(rows)
    print(len(rows),'pairs',sum(r[-3] for r in rows),'unique poses',sum(r[-2] for r in rows),'narrow tests')
if __name__=='__main__':
    original=eco.merged('BP')
    revised=upgrade(original)
    test_motion(revised,[n for n,p in revised.items() if p is not original.get(n) and n!=BOARD],HERE/'motion.csv')
