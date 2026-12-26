"""Rebuild CAD from frame.py. Output engineering envelopes and named, reimport-checked STEP solids."""
from frame import *
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse,BRepAlgoAPI_Cut,BRepAlgoAPI_Common
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.STEPControl import STEPControl_Writer,STEPControl_AsIs,STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.StepBasic import StepBasic_Product
from OCP.TCollection import TCollection_HAsciiString
from vendor import shapes,TopAbs_SOLID,bounds
import zipfile
from io import BytesIO
from functools import lru_cache

OUT=ROOT/'outputs'
COLORS={'frame':'455C76','board':'168578','battery':'E3A344','drive':'D76350','joint':'9266B8','wiring':'758799','optics':'344452','electronics':'3C86C4'}
def cad(n):
    a=n.args
    if n.k=='union':return BRepAlgoAPI_Fuse(*[cad(q) for q in a]).Shape()
    if n.k=='cut':return BRepAlgoAPI_Cut(*[cad(q) for q in a]).Shape()
    if n.k=='box':return BRepPrimAPI_MakeBox(gp_Pnt(*a[:3]),*a[3:]).Shape()
    if n.k=='pipe':
        axis=np.subtract(a[3:6],a[:3])
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*a[:3]),gp_Dir(*axis)),a[6],np.linalg.norm(axis)).Shape()
    if n.k=='plate':
        x,y,z,w,d,h,r=a
        p=box(x,y,z,w-2*r,d,h)+box(x,y,z,w,d-2*r,h)
        for i,j in itertools.product([-1,1],repeat=2):p=p+drill(x+i*(w/2-r),y+j*(d/2-r),z,r,h)
        return cad(p)
    raise ValueError(n.k)
def volume(s):
    prop=GProp_GProps()
    BRepGProp.VolumeProperties_s(s,prop)
    return prop.Mass()
def build(p):
    s=cad(p.shape)
    u=ShapeUpgrade_UnifySameDomain(s,True,True,False)
    u.Build()
    part=u.Shape()
    solids=list(shapes(part,TopAbs_SOLID))
    assert len(solids)==1 and BRepCheck_Analyzer(part).IsValid(),(p.name,'disconnected or invalid',len(solids))
    sole=solids[0]
    assert abs(volume(sole)/p.m.volume()-1)<.012,(p.name,volume(sole),p.m.volume())
    return sole
def save_step(path,parts):
    sw=STEPControl_Writer()
    for name,s in parts.items():
        assert sw.Transfer(s,STEPControl_AsIs)==IFSelect_RetDone
    model=sw.Model()
    products=[model.Entity(i) for i in range(1,model.NbEntities()+1) if isinstance(model.Entity(i),StepBasic_Product)]
    assert len(products)==len(parts),(len(products),len(parts))
    for product,name in zip(products,parts):
        tag=TCollection_HAsciiString(name)
        product.SetId(tag);product.SetName(tag)
    assert sw.Write(str(path))==IFSelect_RetDone
    reader=STEPControl_Reader()
    assert reader.ReadFile(str(path))==IFSelect_RetDone
    assert reader.TransferRoots()==len(parts)
    reread=list(shapes(reader.OneShape(),TopAbs_SOLID))
    assert len(reread)==len(parts)
    for (name,s),q in zip(parts.items(),reread):
        assert BRepCheck_Analyzer(q).IsValid() and abs(volume(s)-volume(q))<.005,(path,name)
    return reread
def make(v):
    ps=assembly(v)
    parts={}
    sc=trimesh.Scene()
    with (OUT/f'parts-{v}.csv').open('w',newline='') as f,zipfile.ZipFile(OUT/f'frame-{v}-stl.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        w=csv.writer(f)
        w.writerow(['name','kind','joint_group','xmin','ymin','zmin','xmax','ymax','zmax','cad_volume_mm3','sampled_mesh_mm3'])
        for name,p in ps.items():
            print(v,name,flush=True)
            shape=parts[name]=build(p)
            w.writerow([name,p.kind,p.group,*bounds(shape),round(volume(shape),4),round(p.m.volume(),4)])
            tri=to_tri(p.m)
            if p.kind=='frame':
                buf=tri.export(file_type='stl')
                check=trimesh.load_mesh(BytesIO(buf),file_type='stl')
                assert check.is_volume and check.body_count==1,(name,check.is_volume,check.body_count)
                z.writestr(name+'.stl',buf)
            tri.visual.face_colors=[*bytes.fromhex(COLORS[p.kind]),255]
            tri.apply_transform(np.array([[.001,0,0,0],[0,0,.001,0],[0,-.001,0,0],[0,0,0,1]]))
            sc.add_geometry(tri,node_name=name,geom_name=name)
    sc.export(OUT/f'assembly-{v}.glb')
    assert len(trimesh.load_scene(OUT/f'assembly-{v}.glb').geometry)==len(parts)
    cadparts=save_step(OUT/f'assembly-{v}.step',parts)
    save_step(OUT/f'frame-{v}.step',{k:s for k,s in parts.items() if ps[k].kind=='frame'})
    with (OUT/f'step-common-{v}.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['part1','part2','intersection_mm3'])
        for (n,x),(m,y) in itertools.combinations(zip(parts,cadparts),2):
            c=BRepAlgoAPI_Common(x,y);assert c.IsDone()
            vol=volume(c.Shape())
            w.writerow([n,m,round(vol,7)])
            assert abs(vol)<.0001,(n,m,vol)
    print('OK',v,flush=True)
if __name__=='__main__':
    for variant in 'AB':make(variant)
