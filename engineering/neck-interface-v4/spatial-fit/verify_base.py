from pathlib import Path
import FreeCAD as F, Part as P, Mesh, sys
d=F.openDocument(sys.argv[1])
m=Mesh.Mesh(str(Path(__file__).with_name('jetson_base.stl')))
print('mesh',m.CountFacets,m.isSolid(),flush=True)
s=P.Shape()
s.makeShapeFromMesh(m.Topology,0.0001)
print('parts',s.ShapeType,len(s.Shells),[a.isClosed() for a in s.Shells],flush=True)
solids=[P.makeSolid(a).removeSplitter() for a in s.Shells if a.isClosed()]
print('volumes',[a.Volume for a in solids],flush=True)
for n in ('LeftUpright','RightUpright','LeftBacker','RightBacker'):
 o=d.getObject(n).Shape
 print(n, [o.common(a).Volume for a in solids],flush=True)
# Final V4 drill datum: full original plate thickness before drilling.
for x in (-50,50):
 for y in (-76,-56):
  h=P.makeCylinder(1.7,5,F.Vector(x,y,11))
  vol=sum(h.common(a).Volume for a in solids)
  print('Drill (x,y), overlap/full volume mm^3', (x,y), round(vol,5),round(h.Volume,5),flush=True)
