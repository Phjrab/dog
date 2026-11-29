import sys,json
from pathlib import Path
import FreeCAD as A
import Part as P
dst=Path(__file__).parent
doc=A.openDocument(sys.argv[1]); objs=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
parts={}
bboxes={'Jetson_OEM_STL_AABB':(-51.5001,-45.5001,38.0999,51.5001,45.3770,72.8661),'Pi5_OEM_STL_AABB':(-28.0001,-38.9501,41.5199,29.6304,49.5501,60.4961),'Pi_cooler_reconstruction_STL_AABB':(-21.581,-37.551,42.599,21.051,25.651,56.301)}
bb=[]
for o in objs:
 s=o.Shape
 vv,ff=s.tessellate(.15)
 parts[o.Name]=[[list(v) for v in vv],[list(f) for f in ff]]
 for dev,x in bboxes.items():
  a,b,c,d,e,f=x
  p=P.makeBox(d-a,e-b,f-c,A.Vector(a,b,c))
  gap=s.distToShape(p)[0]
  vol=s.common(p).Volume if s.BoundBox.intersect(p.BoundBox) else 0.
  bb.append((o.Name,dev,gap,vol))
(dst/'v4-mesh.json').write_text(json.dumps(parts))
(dst/'board_aabb.csv').write_text('v4_part,board,aabb_gap_mm,aabb_overlap_mm3\n'+'\n'.join(f'{a},{b},{g:.8f},{v:.8f}' for a,b,g,v in bb)+'\n')
