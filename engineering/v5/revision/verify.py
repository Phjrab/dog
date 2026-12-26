"""R2 in both shells. Verify all six nominal controller tracks and V5 angle grid in relative coordinates."""
from functools import lru_cache
import csv
import itertools
import json
import sys
import time

from assembly import HERE,V5,merged,group,np,translation,INPUT
from frame import PIVOT, TAIL, md, solid, trimesh
from module_checks import shell_parts
from validate import sweep, bounds_enclosed
from scipy.spatial.transform import Rotation

sys.path.insert(0,str(V5/'software'))
from drive.planner import library,calibration

def poses():
    for source,index,angles in sweep():
        yield source+'-'+str(index),angles
    for name,seq in library(calibration()).items():
        for i,fr in enumerate(seq):
            b,c,a,t=fr.degrees
            yield name+'-'+str(i),(a,b,c,t)


samples=list(poses())
labels=np.array([name for name,_ in samples])
a,b,c,t=np.array([pose for _,pose in samples]).T


@lru_cache(None)
def transform(g):
    pivot=PIVOT
    zero=np.zeros(len(a))
    def rot(y=zero,p=zero,r=zero):
        return Rotation.from_euler('ZXY',np.stack([y,p,r],-1),degrees=True).as_matrix()
    R=rot()
    if g=='yaw':R=rot(a)
    elif g=='pitch':R=rot(a,b)
    elif g=='head':R=rot(a,b,c)
    elif g=='tail':R,pivot=rot(t),TAIL
    elif g=='tail_input':R,pivot=rot(t),INPUT
    elif g=='tail_link':return R,np.array([translation(angle) for angle in t])
    elif g in ('pinion_x','pinion_y'):
        x=g=='pinion_x'
        q=np.array([0.,-62.,209.] if x else [0.,-84.,207.])
        parent=rot(a) if x else rot(a,b)
        R=rot(a,-4*b) if x else rot(a,b,-2*c)
        return R, PIVOT + parent@(q-PIVOT) - R@q
    else:assert g=='fixed',g
    return R, pivot-R@pivot


@lru_cache(None)
def relative(g,h):
    r,x=transform(g)
    s,y=transform(h)
    inv=s.transpose((0,2,1))
    u=inv@r
    v=(inv@(x-y)[:,:,None])[:,:,0]
    # Identical relative poses have identical shape intersections.
    table=np.column_stack((u.reshape(-1,9),v))
    _,indices=np.unique(table.round(10),axis=0,return_index=True)
    return np.concatenate((u[indices],v[indices,:,None]),axis=2),labels[indices]


def run():
    start=time.monotonic()
    parts=merged()
    shapes={k:p.m for k,p in parts.items()}
    groups={k:group(p) for k,p in parts.items()}
    for mode in ('print','felt'):
        skins=shell_parts('B',mode)
        for k in ('body','intake','left','right'):
            skins[k]=solid(trimesh.load_mesh(V5/'thermal/assembled'/(mode+'-'+k+'.stl')))
        for k,obj in skins.items():
            key=mode+'-'+k
            shapes[key]=obj
            groups[key]='head' if k.startswith('head') else 'tail' if k.startswith('tail') else 'fixed'
    boxes={k:np.array(o.bounding_box()).reshape((2,3)) for k,o in shapes.items()}
    # Check internal pairs and every R2 part against each skin, mount and duct.
    # The original manufactured skin-to-skin tests are separate.
    rows=[]
    for n,k in itertools.combinations(shapes,2):
        if n not in parts:continue
        if n=='Orin_Nano_P3766' and k.endswith(('-intake','-left','-right')):
            continue  # The board envelope is solid air here. See the 1,393-box OEM checks.
        if groups[n]==groups[k] and k in parts:continue  # Already tested in the neutral STEP.
        m,nm=(n,k) if shapes[n].num_tri()<shapes[k].num_tri() else (k,n)
        source,target=shapes[m],shapes[nm]
        A,tags=relative(groups[m],groups[nm])
        lo,hi=boxes[m]
        centre=A[:,:,:3]@((lo+hi)/2)+A[:,:,3]
        half=np.abs(A[:,:,:3])@((hi-lo)/2)
        left,right=boxes[nm]
        candidates=np.flatnonzero(np.all((centre+half>=left-1e-5)&(centre-half<=right+1e-5),axis=1))
        worst=0.
        at=''
        # A rigid part cannot collide if the furthest any of its points
        # could travel is strictly smaller than a previously proven gap.
        pending=candidates
        radius=float(np.linalg.norm((hi-lo)/2))
        evaluated=0
        while len(pending):
            i=pending[0]
            pending=pending[1:]
            evaluated+=1
            obj=source.transform(A[i])
            distance=obj.min_gap(target,24.)
            if distance<1.e-6 or bounds_enclosed(obj.bounding_box(),target.bounding_box()):
                overlap=obj^target
                vol=abs(overlap.volume())
                assert overlap.status()==md.Error.NoError
                if vol>worst:worst,at=vol,tags[i]
                if vol>1.e-9:continue
            if distance>.02 and len(pending)>1:
                # Translation of the centre plus the Frobenius norm bound
                # of the rotation difference times the enclosing radius.
                shift=np.linalg.norm(centre[pending]-centre[i],axis=1)
                turn=np.linalg.norm(A[pending,:,:3]-A[i,:,:3],axis=(1,2))
                pending=pending[shift+turn*radius>=distance-.002]
        row=[n,k,len(tags),len(candidates),round(worst,8),at,evaluated]
        if worst>.0001:print('FAIL',row,flush=True)
        rows.append(row)
        if len(rows)%100==0:print(n,len(rows),round(time.monotonic()-start,1),flush=True)
    with (HERE/'motion-pairs.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['first','second','relative_samples','bounds_candidates','max_intersection_mm3','worst','mesh_tests'])
        out.writerows(rows)
    stats={'poses':len(samples),'controller_frames':len(samples)-len(list(sweep())),
           'pairs':len(rows),'relative_samples':sum(r[2] for r in rows),
           'candidates':sum(r[3] for r in rows),'mesh_tests':sum(r[6] for r in rows),'failures':[r for r in rows if r[4]>.0001]}
    print(stats,flush=True)
    (HERE/'motion-result.json').write_text(json.dumps(stats,indent=2)+'\n')
    assert not stats['failures']


if __name__=='__main__':run()
