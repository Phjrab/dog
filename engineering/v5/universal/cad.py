"""R2/U1 open housings with actual separate, captive-by-bolt replacement feet."""
from housing import *
import argparse,io,csv,zipfile
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon,BRepBuilderAPI_MakeFace,BRepBuilderAPI_Sewing,BRepBuilderAPI_MakeSolid
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from export import save_step,build,volume,BRepCheck_Analyzer
from vendor import shapes,TopAbs_SOLID

def faceted(m):
    # Turn the exact sampled conformal surface into a sewn solid. Preserve its
    # sampled faces instead of fitting a spline that could erase the gap.
    mesh=to_tri(m)
    if not mesh.is_volume or mesh.body_count!=1:raise ValueError('Expected a positive connected volume')
    stitch=BRepBuilderAPI_Sewing(1.e-6)
    pts=[gp_Pnt(*p) for p in mesh.vertices]
    for a,b,c in mesh.faces:
        tri=BRepBuilderAPI_MakePolygon(pts[a],pts[b],pts[c],True)
        stitch.Add(BRepBuilderAPI_MakeFace(tri.Wire()).Face())
    stitch.Perform()
    if stitch.NbFreeEdges():raise ValueError(('Open shell',stitch.NbFreeEdges()))
    result=BRepBuilderAPI_MakeSolid(TopoDS.Shell(stitch.SewedShape())).Solid()
    unify=ShapeUpgrade_UnifySameDomain(result,True,True,False)
    unify.Build()
    u=list(shapes(unify.Shape(),TopAbs_SOLID))
    if len(u)==1 and BRepCheck_Analyzer(u[0]).IsValid() and abs(volume(u[0])-m.volume())<.005:
        result=u[0]
    if not BRepCheck_Analyzer(result).IsValid() or abs(volume(result)-m.volume())>.005:
        raise ValueError(('STEP solid',m.volume(),volume(result)))
    return result

def build_all(profiles,dest):
    dest.mkdir(exist_ok=True,parents=True)
    solids={}
    rows=[]
    with zipfile.ZipFile(dest/'U1-structure-stl.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for profile in profiles:
            for st,items in objects(profile):
                for k,m in items.items():
                    folder=profile.name if k=='shoe' else 'common'
                    name=st.tag+'_'+k
                    if (folder,name) in solids:continue
                    print(folder,name,m.num_tri(),flush=True)
                    if k in ('housing','shoe'):
                        mesh=to_tri(m)
                        data=mesh.export(file_type='stl')
                        check=trimesh.load_mesh(io.BytesIO(data),file_type='stl')
                        assert check.is_volume and check.body_count==1
                        z.writestr(folder+'/'+name+'.stl',data)
                        model=faceted(m)
                    else:
                        model=build(Part(name,'joint',st.hardware()[int(k=='nut')]))
                    solids[folder,name]=model
                    rows.append([folder,name,*st.pin,*st.outward,*np.round(m.bounding_box(),5),round(volume(model),5)])
    # Common shell structures and hardware are shared by all supported profiles.
    with (dest/'catalog.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['set','name','pinX','pinY','pinZ','dirX','dirY','dirZ','x_min','y_min','z_min','x_max','y_max','z_max','step_mm3'])
        w.writerows(rows)
    for profile in profiles:
        models={name:m for (f,name),m in solids.items() if f in ('common',profile.name)}
        save_step(dest/('U1-'+profile.name+'.step'),models)
        if profile==BASE:
            for module in 'HCT':
                group={name:m for name,m in models.items() if name.startswith(module)}
                save_step(dest/('U1-'+module+'.step'),group)
    print('STEP and STL verified',len(rows))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--profile',type=Path)
    args=parser.parse_args()
    if args.profile:build_all([args.profile],HERE/'trial'/args.profile.name)
    else:build_all([BASE,WIDE],HERE)
