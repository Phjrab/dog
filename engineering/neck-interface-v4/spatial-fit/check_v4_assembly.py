import csv,sys,json,itertools
from pathlib import Path
from math import radians
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
p=Path(__file__).parent
raw=json.loads((p/'v4-mesh.json').read_text())
d={k:([Vector(v) for v in vs],fs) for k,(vs,fs) in raw.items()}
def load(name):
 bpy.ops.wm.stl_import(filepath=str(p/f'{name}.stl'))
 o=bpy.context.object; vs=[v.co.copy() for v in o.data.vertices]; fs=[tuple(f.vertices) for f in o.data.polygons]
 bpy.data.objects.remove(o,do_unlink=True)
 return vs,fs
def bvh(g,R=None,c=None):
 vs,fs=g
 return BVHTree.FromPolygons(vs if R is None else [c+R@(v-c) for v in vs],fs,all_triangles=True)
Vold={k:load(f'old_{k}') for k in ('pitch','roll','head','camera')}
F=[]
yawname=next((k for k in d if 'yawyoke' in k.lower()),None)
assert yawname, list(d)
shaftname=next((k for k in d if 'hollowshaft' in k.lower()),None)
for k,g in d.items():
 if k not in (yawname,shaftname):F.append((k,bvh(g)))
Y=Vector((0,-62,189))
E=('skin','base','rail','tray','ducts','pack','pack_tray','pcb','cooler','io','cable','auxiliary','panels')
rows=[]
for board in ('jetson','pi'):
 for k in E:
  e=bvh(load(f'{board}_{k}'))
  for j,f in F+([(shaftname,bvh(d[shaftname]))] if shaftname else []):
   hits=len(f.overlap(e));rows.append((board,j,k,'Fixed',hits))
  for a in range(-30,31,5):
   f=bvh(d[yawname],Matrix.Rotation(radians(a),3,'Z'),Y)
   hits=len(f.overlap(e));rows.append((board,yawname,k,f'{a}',hits))
with open(p/'v4-static-assembly-collision.csv','w') as f:
 w=csv.writer(f);w.writerow(('board','v4_part','v3_part','yaw_deg','triangle_pairs_intersect'));w.writerows(rows)
print('STATIC tested',len(rows),'positive',sum(x[-1]>0 for x in rows),flush=True)
print('STATIC unique positives',sorted(set(tuple(x[:3]) for x in rows if x[-1])),flush=True)
r2=[]
for a in range(-30,31,5):
 rz=Matrix.Rotation(radians(a),3,'Z');newy=bvh(d[yawname],rz,Y)
 comparison=F+[(yawname,newy)]
 for b,c in itertools.product(range(-15,16,5),range(-12,13,3)):
  rp=rz@Matrix.Rotation(radians(b),3,'X')
  rr=rp@Matrix.Rotation(radians(c),3,'Y')
  for n,v in Vold.items():
   m=bvh(v,rp if n=='pitch' else rr,Y)
   for nn,x in comparison:
    h=len(m.overlap(x))
    r2.append((a,b,c,n,nn,h))
with open(p/'v4-neck-moving-collision.csv','w') as f:
 w=csv.writer(f);w.writerow(('yaw_deg','pitch_deg','roll_deg','legacy_part','v4_part','triangle_pairs_intersect'));w.writerows(r2)
print('MOVING tested',len(r2),'positive',sum(x[-1]>0 for x in r2),flush=True)
print('MOVING unique positives',sorted(set(tuple(x[3:5]) for x in r2 if x[-1])),flush=True)
