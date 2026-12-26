"""Manufacturing-space copies of common modules. Insertion points are stored in interface.json."""
from interfaces import *
from export import build,save_step,bounds,volume,BRepAlgoAPI_Common,BytesIO,zipfile,OUT,COLORS
def export_all():
    d=MDIR/'cad'; d.mkdir(exist_ok=True)
    catalog={}
    with (MDIR/'items.csv').open('w',newline='') as f,(MDIR/'step-checks.csv').open('w',newline='') as g:
        w=csv.writer(f)
        w.writerow(['body','module','name','kind','joint','xmin','ymin','zmin','xmax','ymax','zmax','cad_mm3'])
        check=csv.writer(g)
        check.writerow(['body','first','second','intersection_mm3'])
        for v in 'AB':
            groups=modules_for(v)
            all_parts={}
            scene=trimesh.Scene()
            for mod,parts in groups.items():
                key=mod+('-'+v if mod=='C1' else '')
                solids={}
                for n,p in parts.items():
                    print(v,mod,n,flush=True)
                    b=solids[n]=build(p)
                    w.writerow([v,mod,n,p.kind,p.group,*bounds(b),round(volume(b),6)])
                    tri=to_tri(p.m)
                    tri.visual.face_colors=[*bytes.fromhex(COLORS[p.kind]),255]
                    tri.apply_transform(np.array([[.001,0,0,0],[0,0,.001,0],[0,-.001,0,0],[0,0,0,1]]))
                    scene.add_geometry(tri,node_name=mod+' - '+n,geom_name=mod+' - '+n)
                if key in catalog:
                    assert list(solids)==list(catalog[key])
                    for n,new in solids.items():
                        base=catalog[key][n]
                        common=BRepAlgoAPI_Common(new,base);assert common.IsDone()
                        assert abs(volume(new)+volume(base)-2*volume(common.Shape()))<.0001,(n,'different')
                else:
                    catalog[key]=solids
                    save_step(d/(key+'.step'),solids)
                    save_step(d/(key+'-frame.step'),{n:s for n,s in solids.items() if parts[n].kind=='frame'})
                    with zipfile.ZipFile(d/(key+'-stl.zip'),'w',compression=zipfile.ZIP_DEFLATED) as z:
                        for n,p in parts.items():
                            if p.kind!='frame':continue
                            data=to_tri(p.m).export(file_type='stl')
                            tri=trimesh.load_mesh(BytesIO(data),file_type='stl')
                            assert tri.is_volume and tri.body_count==1,(n,tri.is_volume,tri.body_count)
                            z.writestr(n+'.stl',data)
                all_parts.update(solids)
            scene.export(d/f'M1-{v}.glb')
            assert len(trimesh.load_scene(d/f'M1-{v}.glb').geometry)==len(all_parts)
            reloaded=save_step(d/f'M1-{v}.step',all_parts)
            for (n,x),(m,y) in itertools.combinations(zip(all_parts,reloaded),2):
                c=BRepAlgoAPI_Common(x,y);assert c.IsDone()
                vol=volume(c.Shape())
                check.writerow([v,n,m,round(vol,8)])
                assert abs(vol)<.0001,(n,m,vol)
            print('✓',v,len(all_parts),flush=True)
    print('H1 and T1: CAD symmetry differences below 0.0001 mm^3')
if __name__=='__main__':export_all()
