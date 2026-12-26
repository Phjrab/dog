"""Read the actual five printable 3MF panels; emit a four-material articulated glTF."""
from pathlib import Path
import csv
import json
import math
import struct

import numpy as np
from scipy.spatial.transform import Rotation
import trimesh

from pack import HERE, LABEL, read_3mf
from geometry import PIVOT, TAIL

DEST=HERE/'printed-greeting.glb'

def linear(rgb):
    srgb=[int(rgb[i:i+2],16)/255 for i in (1,3,5)]
    return [v/12.92 if v<.04 else ((v+.055)/1.055)**2.4 for v in srgb]

def assemble():
    with (HERE/'panels.csv').open() as f:
        plates={r['panel']:r for r in csv.DictReader(f) if r['variant']=='print'}
    for panel,info in plates.items():
        for color,t in read_3mf(HERE/'print'/(panel+'.3mf')).items():
            shift=np.array([float(info['shift_'+axis+'_mm']) for axis in 'xyz'])
            rot=Rotation.from_euler('x',-float(info['rotate_x_deg']),degrees=True)
            t.vertices=rot.apply(t.vertices-shift)
            yield panel,color,t

def make_model():
    with (HERE.parent/'motion/greeting-poses.csv').open() as f:
        frames=list(csv.DictReader(f))
    gltf={"asset":{"version":"2.0","generator":"Maltese V5, reconstructed from 3MF"},
          "scene":0,"scenes":[{"nodes":[0]}],
          "nodes":[{"name":"Maltese","children":[1,2,3],
                    "rotation":Rotation.from_euler('x',-90,degrees=True).as_quat().tolist()}],
          "meshes":[],"animations":[],"materials":[],
          "buffers":[],"bufferViews":[],"accessors":[]}
    stream=bytearray()

    def add(data,kind,dtype='<f4',target=None):
        a=np.ascontiguousarray(data,dtype=dtype)
        if not np.isfinite(a).all():
            raise ValueError(kind)
        view={"buffer":0,"byteOffset":len(stream),"byteLength":a.nbytes}
        if target:
            view["target"]=target
        stream.extend(a.tobytes())
        info={"componentType":5126 if a.dtype.kind=='f' else 5125,
              "count":len(a),"type":kind,"bufferView":len(gltf["bufferViews"])}
        if kind=='SCALAR' or target==34962:
            info.update(min=np.atleast_1d(a.min(axis=0)).tolist(), max=np.atleast_1d(a.max(axis=0)).tolist())
        gltf["bufferViews"].append(view)
        gltf["accessors"].append(info)
        return len(gltf['accessors'])-1

    for i,(label,hex_color) in enumerate(LABEL):
        dest={"name":label,"pbrMetallicRoughness":{"metallicFactor":0.,"roughnessFactor":.32 if i>1 else .57,
              "baseColorFactor":[*linear(hex_color),1.]}}
        gltf['materials'].append(dest)
    pivots=np.array([[0,0,0],PIVOT,TAIL])
    for i,name in enumerate(('Body','Head','Tail')):
        gltf['nodes'].append({'name':name,'mesh':i,'translation':(pivots[i]*.001).tolist()})
        gltf['meshes'].append({'name':name,'primitives':[]})
    for panel,color,t in assemble():
        group={1:1,2:1,3:0,4:0,5:2}[int(panel[:2])]
        t=t.smooth_shaded
        pos=(t.vertices-pivots[group])*.001
        norms=np.array(t.vertex_normals)
        bad=np.linalg.norm(norms,axis=1)<.5
        norms[bad]=(0.,0.,1.)
        norms/=np.linalg.norm(norms,axis=1)[:,None]
        primitive={"material":color, "mode":4,
                   "attributes":{"POSITION":add(pos,'VEC3',target=34962),
                                 "NORMAL":add(norms,'VEC3',target=34962)},
                   "indices":add(t.faces.reshape(-1),'SCALAR','<u4',target=34963),
                   "extras":{"panel":panel}}
        gltf['meshes'][group]['primitives'].append(primitive)
    angles=np.array([[float(row[k+'_deg']) for k in ('yaw','pitch','roll','wag')] for row in frames])
    time=add(np.array([float(row['time_s']) for row in frames]),'SCALAR')
    head=Rotation.from_euler('ZXY',angles[:,:3],degrees=True).as_quat()
    tail=Rotation.from_euler('z',angles[:,3:4],degrees=True).as_quat()
    anim={"name":"Welcome home","samplers":[],"channels":[]}
    for i,q in enumerate((head,tail)):
        if not np.allclose(q[0],q[-1],atol=1e-6):
            raise ValueError('Loop does not close')
        anim['samplers'].append({"input":time,"output":add(q,'VEC4'),"interpolation":"LINEAR"})
        anim['channels'].append({"sampler":i,"target":{"node":2+i,"path":"rotation"}})
    gltf['animations'].append(anim)
    gltf['buffers'].append({"byteLength":len(stream)})
    meta=json.dumps(gltf,separators=(',',':')).encode()
    meta+=b' '*(-len(meta)%4)
    chunks=struct.pack('<I4s',len(meta),b'JSON')+meta+struct.pack('<I4s',len(stream),b'BIN\0')+stream
    DEST.write_bytes(struct.pack('<4sII',b'glTF',2,len(chunks)+12)+chunks)
    # Parse the animation values from the binary stream. Verify the landmark trajectory.
    raw=DEST.read_bytes()
    n=struct.unpack_from('<I',raw,12)[0]
    data=json.loads(raw[20:20+n])
    for i,(marker,origin) in enumerate([('nose',PIVOT),('tail_marker',TAIL)]):
        slot=data['animations'][0]['samplers'][i]['output']
        accessor=data['accessors'][slot]
        view=data['bufferViews'][accessor['bufferView']]
        qs=np.frombuffer(raw,dtype='<f4',count=4*len(frames),offset=28+n+view['byteOffset']).reshape(-1,4)
        expected=np.array([[float(row[marker+'_'+axis+'_mm']) for axis in 'xyz'] for row in frames])
        xyz=Rotation.from_quat(qs).apply(expected[0]-origin)+origin
        diff=np.linalg.norm(xyz-expected,axis=1).max()
        print(marker,'marker max error (mm)',diff)
        if diff>.01:
            raise ValueError('Wrong pivot transform')
    print('GLB bytes',len(raw))

if __name__=='__main__':
    make_model()
