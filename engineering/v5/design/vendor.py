"""Read private STEP files from CLI directory, emit only dimensions, hole datums and hashes."""
from pathlib import Path
import sys,hashlib,json
from OCP.STEPControl import STEPControl_Reader
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID,TopAbs_FACE
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.TopoDS import TopoDS
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.BRepAdaptor import BRepAdaptor_Surface
def shapes(s,kind):
 it=TopExp_Explorer(s,kind)
 while it.More():
  yield it.Current()
  it.Next()
def bounds(s):
 b=Bnd_Box()
 BRepBndLib.AddOptimal_s(s,b,False,False)
 return [round(r,4) for r in b.CornerMin().Coord()+b.CornerMax().Coord()]
def read(p):
 reader=STEPControl_Reader()
 reader.ReadFile(str(p))
 if not reader.TransferRoots():raise ValueError(p)
 shape=reader.OneShape()
 parts=list(shapes(shape,TopAbs_SOLID))
 out={'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bounds':bounds(shape),'solids':len(parts)}
 print(out,flush=True)
 if 'P3766' in p.name:
  for i in [274,1266]:
   print('checking solid',i+1,bounds(parts[i]))
   holes=set()
   for f in shapes(parts[i],TopAbs_FACE):
    g=BRepAdaptor_Surface(TopoDS.Face(f))
    if g.GetType()!=GeomAbs_Cylinder: continue
    cy=g.Cylinder()
    if abs(cy.Axis().Direction().Z())<.99 or cy.Radius()<1:continue
    pt=cy.Location()
    holes.add((round(pt.X(),3),round(pt.Y(),3),round(cy.Radius(),3)))
   print(sorted(holes),flush=True)
   out['cylinders_'+str(i+1)]=sorted(holes)
 else:
  out['output_bounds']=[bounds(parts[i]) for i in ([19,21] if '2XC' in p.name else [3])]
 return out
if __name__=='__main__':
 files=['2XC-430.stp','XL,XC-330.stp','P3766-P3768SKU4-P3767ENVELOPE.stp']
 results=[read(Path(sys.argv[1])/name) for name in files]
 (Path(__file__).parent/'vendor-check.json').write_text(json.dumps(results,indent=2))
