"""Extract visible component meshes from the repository's neutral appearance in world mm."""
from pathlib import Path
import json, sys
import numpy as np
import bpy
import trimesh
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base.parents[1]/"docs/modeling"))
from compare_v3 import load_inputs
load_inputs()
folder=base/"outputs/reference"
folder.mkdir(exist_ok=True,parents=True)
manifest={}
for o in bpy.context.scene.objects:
    if o.type!='MESH' and not o.name.startswith('Subtle wool mouth'): continue
    if o.name.startswith('Seamless'): continue
    name=next((v for k,v in [('Continuous','body'),('Head with','head'),('Soft tucked','tail'),('Recessed','collar'),('Left folded','earL'),('Right folded','earR'),('Concentric','optic'),('Left-eye','glass'),('Ordinary','eye'),('Rounded','nose'),('Subtle','mouth')] if o.name.startswith(k)),o.name)
    data=o.to_mesh()
    data.calc_loop_triangles()
    mesh=trimesh.Trimesh([np.array(o.matrix_world@v.co)*1000 for v in data.vertices],[t.vertices[:] for t in data.loop_triangles],process=True)
    mesh.export(folder/(name+'.stl'))
    manifest[name]={'name':o.name,'bounds_mm':mesh.bounds.round(3).tolist(),'closed':bool(mesh.is_watertight),'volume_mm3':round(float(mesh.volume),1)}
    print(name, manifest[name])
    o.to_mesh_clear()
(folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
