from pathlib import Path
import numpy as np,sys
import shapely as sh,trimesh
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base.parents[1]/"docs/modeling"))
from compare_v3 import body_slice
tri=trimesh.load_mesh(base/'outputs/reference/body.stl').triangles
heights=[14,20,23,28,32,37,43,48,55,62,70,78,85,95,105,112,120,130,140,150,160,170,180,190]
xs=[0,12,20,26,32,40,46,50,53,56,59,63,66,70]
print('  Z', ''.join(f'{x:>8}' for x in xs))
for z in heights:
 p=body_slice(tri,z).buffer(-4)
 def rng(x):
  a=p.intersection(sh.LineString([(x,-240),(x,240)]))
  if a.is_empty:return '  .'
  b=max(sh.get_parts(a),key=lambda g:g.length)
  return f'{int(b.bounds[1])}/{int(b.bounds[3])}'
 print(f'{z:3d}', ''.join(f'{rng(x):>8}' for x in xs))
