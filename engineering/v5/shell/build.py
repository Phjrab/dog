"""Generate the interchangeable covers. No GPU, network or installed slicer required."""
import hashlib
from itertools import product

import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial.transform import Rotation

from geometry import (HERE, WORK, M, PIVOT, TAIL, block, ball, cyl, source,
                      combine, closed_main, offsets, to_tri, move, solid, md, iso, triangles)

def body_layers():
    return offsets('body', source('body'), (0,-1.6,-2.5,-3.7),1.0)

def head_layers():
    outer = combine(*(source(k) for k in ('head','earL','earR','eye','glass','nose')))
    print('Head solids', [round(i.volume()) for i in outer.decompose()], flush=True)
    return offsets('head',outer, (0,-1.2,-2.5,-3.7),.75)

def tail_layers():
    return offsets('tail',source('tail'), (0,-1.2,-2.5,-3.7,2.2),.84)

BODY_SEAM=-.5
HEAD_SEAM=-77.
TAIL_SLOPE=.34
TAIL_ORIGIN=100.+58.*TAIL_SLOPE
OUT=HERE/'assembled'
OUT.mkdir(exist_ok=True)

def chain(points,r):
    shapes = [M.sphere(r,16).translate(p) for p in points]
    return combine(*[(a+b).hull() for a,b in zip(shapes,shapes[1:])])

def cut_tail(m,offset=0.):
    n=np.array([0.,1.,TAIL_SLOPE])
    return m.trim_by_plane(n, TAIL_ORIGIN/np.linalg.norm(n)+offset)

def cache_path(name,ref):
    basis = (HERE/'build.py').read_bytes() + (HERE/'geometry.py').read_bytes()
    tag = hashlib.sha256(basis + triangles(ref).tobytes()).hexdigest()[:12]
    return WORK / f'{name}-{tag}.npz'

def trim_by_roof(body,head):
    # Conservative exclusion above a sampled lower envelope of all head poses.
    # The additional dilated region leaves room for the fibre seam.
    target=cache_path('neck-space',head)
    if not target.exists():
        p=to_tri(head).vertices
        p=p[p[:,2]<240]-PIVOT
        low=np.full((241,283),230.,dtype='f8')
        for a,b,c in product(range(-30,31,5),range(-15,16,5),range(-12,13,3)):
            pts=p@Rotation.from_euler("ZXY",[a,b,c],degrees=True).as_matrix().T+PIVOT
            idx=np.rint(pts[:,:2]+[120,185]).astype(np.int32)
            mask=(idx[:,0]>=0)&(idx[:,0]<241)&(idx[:,1]>=0)&(idx[:,1]<283)
            np.minimum.at(low,(idx[mask,0],idx[mask,1]),pts[mask,2])
        low=ndimage.gaussian_filter(ndimage.minimum_filter(low, size=11),1.4)-3.
        # The opening also clears the yaw bearing at the rear of the throat.
        x,y=np.ogrid[-120:121,-185:98]
        low=np.minimum(low, 153. + np.maximum(np.sqrt(x**2+(y+62)**2)-40,0)*.83)
        z=np.arange(130.,243.,1.0)
        grid=np.maximum(low[:,:,None]-z,z-238.5)
        grid[0]=grid[-1]=grid[:,0]=grid[:,-1]=50.
        vol=iso(grid.astype('f4'),np.array([-120.,-185.,130.]),1.,0.,.13)
        data=vol.to_mesh64()
        np.savez(target,points=data.vert_properties,faces=data.tri_verts)
    with np.load(target) as data:
        cutter=M(md.Mesh64(data['points'],data['faces']))
    return body-cutter

def tail_fairing(tail_outer):
    # Samples spaced by three degrees, with 2.2 mm normal offset on each pose.
    cache=cache_path('tail-space',tail_outer)
    if not cache.exists():
        tip=cut_tail(tail_outer,-2.2).simplify(.16)
        sweep=combine(*(move(tip,TAIL,a) for a in range(-18,19,3)))
        data=sweep.simplify(.13).to_mesh64()
        np.savez(cache,points=data.vert_properties,faces=data.tri_verts)
    with np.load(cache) as data:
        return M(md.Mesh64(data['points'],data['faces']))

def stitch(plane,zs):
    return combine(*(cyl((0,plane+d,z),0,1.2,330.,18) for d in (-4.,4.) for z in zs))

def vents():
    return combine(*[combine(block((0.,y,72.),(300.,3.8,16.)),
                           cyl((0.,y,64.),0,1.9,300.,24),
                           cyl((0.,y,80.),0,1.9,300.,24))
                   for y in (4.,10.,16.,22.,28.,34.)])

def body_finish(m,tail_room,head):
    cover=trim_by_roof(m,head)
    piercings=combine(vents(),stitch(BODY_SEAM,[42.,103.,139.]),
                     cyl([0,112.,58.],1,6.5,64.,64),
                     chain([(42.,84.,58.),(52.,124.,58.)],5.))
    return cover - tail_room - piercings

def head_finish(m):
    main_opening=cyl([0.,-62.,181.],2,45.,72.,88)
    eye=cyl([27.6,-128.,239.15],1,7.1,54.,76)
    return m - combine(main_opening,eye,stitch(HEAD_SEAM,[208.,250.,275.]))

def tail_finish(m):
    return cut_tail(m)-combine(cyl([52.,113.,52.],0,1.2,140.,18),cyl([52.,110.,72.],0,1.2,140.,18))

def record(m,stem):
    pieces=m.decompose()
    print(stem,m.status(),m.num_tri(),[round(n.volume(),2) for n in pieces][:12],m.bounding_box(),flush=True)
    m=closed_main(m)
    # Avoid STL-only collapsed triangles at small CAD intersections.
    m=m.simplify(.009)
    t=to_tri(m)
    path=OUT/(stem+'.stl')
    t.export(path)
    read=trimesh.load_mesh(path)
    print(stem,'file closed',read.is_volume,flush=True)
    if not read.is_volume:
        raise ValueError('STL collapsed region '+stem)
    return m

def preliminary():
    body=body_layers()
    head=head_layers()
    tail=tail_layers()
    print('Building tail clearance',flush=True)
    sweep=tail_fairing(tail[2.2])
    for mode,outer,body_inner,inner in [('print',0,-1.6,-1.2),('felt',-2.5,-3.7,-3.7)]:
        print('Building',mode,flush=True)
        record(head_finish(head[outer]-head[inner]),mode+'-head')
        record(tail_finish(tail[outer]-tail[inner]),mode+'-tail')
        record(body_finish(body[outer]-body[body_inner],sweep,head[0]),mode+'-body')
    print('done',flush=True)

if __name__=='__main__':
    preliminary()
