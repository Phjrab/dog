"""Manufacturing coordinates in mm. V3 reference files come from ../design/neutral.py."""
from __future__ import annotations
from pathlib import Path
import ctypes as ct
import subprocess
import tempfile
import hashlib
import os
import numpy as np
import manifold3d as md
import trimesh
from skimage.measure import marching_cubes

M = md.Manifold
HERE = Path(__file__).resolve().parent
REF = HERE.parent / 'outputs' / 'reference'
WORK = Path(os.environ.get('MALTESE_SHELL_TMP', str(Path(tempfile.gettempdir())/'maltese-v5-shell')))
WORK.mkdir(exist_ok=True, parents=True)
PIVOT = np.array([0., -62., 189.])
TAIL = np.array([52., 124., 58.])

def solid(mesh):
    m = M(md.Mesh64(np.ascontiguousarray(mesh.vertices, dtype=np.float64),
                    np.ascontiguousarray(mesh.faces, dtype=np.uint64)))
    if m.status() != md.Error.NoError:
        raise ValueError(f"Invalid manifold: {m.status()}")
    return m

def triangles(m):
    data = m.to_mesh64()
    return np.ascontiguousarray(data.vert_properties[data.tri_verts, :3], dtype='f8')

def to_tri(m):
    data = m.to_mesh64()
    return trimesh.Trimesh(data.vert_properties[:, :3], data.tri_verts, process=False)

def source(name):
    mesh = trimesh.load_mesh(REF/(name+'.stl'))
    if not mesh.is_volume:
        mesh.update_faces(mesh.nondegenerate_faces())
        mesh.update_faces(mesh.unique_faces())
        mesh.merge_vertices()
        mesh.fix_normals()
    if not mesh.is_volume:
        raise ValueError(f"{name}: original component not closed")
    return solid(mesh)

def combine(*parts):
    return M.batch_boolean(parts, md.OpType.Add)

def ball(center, radii, n=40):
    return M.sphere(1.,n).scale(radii).translate(center)

def block(center, dims):
    return M.cube(dims, center=True).translate(center)

def cyl(center, axis, radius, length, n=36):
    rot = [(0,90,0), (-90,0,0), (0,0,0)][axis]
    return M.cylinder(length,radius,-1,n,True).rotate(rot).translate(center)

def move(m, pivot, yaw, pitch=0., roll=0.):
    return m.translate(-pivot).rotate((0,roll,0)).rotate((pitch,0,0)).rotate((0,0,yaw)).translate(pivot)

def closed_main(m):
    parts=m.decompose()
    return max(parts, key=lambda p:p.volume())

def retessellate(m, tolerance=.058):
    ret = m.simplify(tolerance)
    if ret.status()!=md.Error.NoError or not ret.num_tri():
        raise ValueError(f"Invalid mesh {ret.status()}")
    return ret

def library():
    src = HERE/'distance_field.cpp'
    so = WORK/('field-'+hashlib.sha256(src.read_bytes()).hexdigest()[:12]+'.so')
    if not so.exists():
        subprocess.run([os.getenv("CXX", "c++"),"-std=c++17","-O3","-fPIC","-shared",str(src),"-o",str(so)],check=True)
    dll=ct.CDLL(str(so))
    dll.raster.restype=None
    dll.raster.argtypes=[ct.c_void_p,ct.c_int,ct.c_void_p,ct.c_double,ct.c_int,ct.c_int,ct.c_int,ct.c_double,ct.c_void_p]
    return dll

def field(m, step, band, start=None, shape=None):
    t=triangles(m)
    if start is None:
        start = np.floor(t.min((0,1))-band-2) + np.array([.02391,.14812,.31752])
        shape = np.ceil((t.max((0,1))+band+2-start)/step).astype(int)
    grid=np.empty(shape, dtype='f4')
    library().raster(t.ctypes.data,len(t),start.ctypes.data,step,*shape,band,grid.ctypes.data)
    for k in range(3):
        if min(grid.take([0,-1],axis=k).flat) < 0:
            raise ValueError("Open reference or non-generic sampling lattice")
    return grid, start

def iso(grid, start, step, level, tol=.058):
    points, faces, _, _ = marching_cubes(grid,level=level,allow_degenerate=False)
    mesh=trimesh.Trimesh(np.array(points,dtype='f8')*step+start,faces,process=False)
    if mesh.volume<0:
        mesh.invert()
    if not mesh.is_volume:
        raise ValueError(f"Non-closed isosurface at {level}")
    return retessellate(closed_main(solid(mesh)),tol)

def offsets(name, volume, levels, step):
    key=hashlib.sha256((HERE/'distance_field.cpp').read_bytes()+triangles(volume).tobytes()+str(step).encode()).hexdigest()[:10]
    dest = {v:WORK/(name+'-'+key+'-'+str(v)+'.npz') for v in levels}
    if not all(p.exists() for p in dest.values()):
        print('SDF', name, flush=True)
        grid,start = field(volume,step,max(abs(v) for v in levels)+.9)
        for level,p in dest.items():
            if p.exists():continue
            print('  level',level,flush=True)
            val = iso(grid,start,step,level)
            data=val.to_mesh64()
            np.savez(p,points=data.vert_properties,faces=data.tri_verts)
    result={}
    for level,p in dest.items():
        with np.load(p) as data:
            result[level]=M(md.Mesh64(np.ascontiguousarray(data['points']),np.ascontiguousarray(data['faces'])))
    return result
