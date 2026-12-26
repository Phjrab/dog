"""Check each fixed C1 part against the moving modules and shells in 1,025 poses."""
from check_bp import MODES, modules_for, shell_parts, write, pair
from frame import PIVOT, TAIL, move
from validate import sweep
from scipy.spatial.transform import Rotation
from scipy.spatial import ConvexHull
import numpy as np


def run():
    cases=list(sweep())
    groups={v:modules_for(v) for v in ('BP','THIN16')}
    anchors={v:{k:p.m for k,p in all_groups['C1'].items() if p.group=='fixed'}
             for v,all_groups in groups.items()}
    rotating={k:(p.group,p.m) for items in groups['BP'].values() for k,p in items.items() if p.group!='fixed'}
    for mode in MODES:
        ex=shell_parts('B',mode)
        for n in ('head','head-mount','tail','tail-mount'):
            rotating[mode+'-'+n]=(n.split('-')[0],ex[n])
    rows=[]
    for name,(axis,shape) in rotating.items():
        pivot=TAIL if axis=='tail' else PIVOT
        def pose(a,b,c,t):
            if axis=='tail':
                return t,0.,0.
            return a,b if axis!='yaw' else 0.,c if axis=='head' else 0.
        # Identical poses need only one geometric test.
        orientations=np.unique([pose(*ang) for _,_,ang in cases],axis=0)
        pts=shape.to_mesh64().vert_properties[:,:3]
        verts=pts[ConvexHull(pts).vertices]-pivot
        angles=Rotation.from_euler('ZXY',orientations,degrees=True).as_matrix()
        limits=[]
        for idx in range(3):
            # Extremal projected vertex coordinates bound the whole mesh.
            vals=np.einsum('ij,kj->ik',angles[:,idx,:],verts)+pivot[idx]
            limits.append([vals.min(axis=1),vals.max(axis=1)])
        mins,maxes=np.asarray(limits).transpose((1,2,0))
        for v,fixed in anchors.items():
            for k,station in fixed.items():
                bbox=station.bounding_box()
                separation=np.maximum(mins-bbox[3:],np.array(bbox[:3])-maxes).max(axis=1)
                idx=np.flatnonzero(separation<=.0001)
                actual=0.
                for i in idx:
                    moved=move(shape,pivot,*orientations[i])
                    actual=max(actual,pair(moved,station)[1])
                rows.append([v,k,name,axis,len(cases),len(orientations),len(idx),actual])
                if actual>.0001:
                    raise ValueError(rows[-1])
    write('motion.csv',['layout','stationary_C1','moving','axis_group','pose_samples','unique_relative_poses',
                        'overlapping_bounds_checked_by_boolean','maximum_overlap_mm3'],rows)
    print(len(rows),'pairs',sum(r[-3] for r in rows),'unique poses',sum(r[-2] for r in rows),'narrow tests')

if __name__=='__main__':
    run()
