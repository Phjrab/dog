"""Export E1 variants. Read back and check every STEP solid pair at zero position."""
from eco import *
from export import build,save_step,volume,bounds,BRepAlgoAPI_Common,BytesIO,zipfile,COLORS
def run():
    d=E/'cad';d.mkdir(exist_ok=True)
    with (d/'catalog.csv').open('w',newline='') as f,(d/'interference.csv').open('w',newline='') as g:
        w=csv.writer(f);s=csv.writer(g)
        w.writerow(['body','assembly','name','type','group','xmin','ymin','zmin','xmax','ymax','zmax','cad_mm3'])
        s.writerow(['body','part1','part2','volume_mm3'])
        for v in ('A','B','BP'):
            parts={};sc=trimesh.Scene()
            for code,group in modules_for(v).items():
                subgroup={}
                for n,p in group.items():
                    print(v,code,n,flush=True)
                    b=parts[n]=subgroup[n]=build(p)
                    w.writerow([v,code,n,p.kind,p.group,*bounds(b),round(volume(b),5)])
                    tri=to_tri(p.m)
                    tri.visual.face_colors=[*bytes.fromhex(COLORS[p.kind]),255]
                    tri.apply_transform(np.array([[.001,0,0,0],[0,0,.001,0],[0,-.001,0,0],[0,0,0,1]]))
                    sc.add_geometry(tri,node_name=code+' '+n,geom_name=code+' '+n)
                if v=='A' or code=='C1':
                    key=code+('-'+v if code=='C1' else '')
                    save_step(d/(key+'.step'),subgroup)
                    with zipfile.ZipFile(d/(key+'-frames.zip'),'w',compression=zipfile.ZIP_DEFLATED) as z:
                        for n,p in group.items():
                            if p.kind!='frame':continue
                            m=to_tri(p.m).export(file_type='stl')
                            test=trimesh.load_mesh(BytesIO(m),file_type='stl')
                            assert test.is_volume and test.body_count==1,n
                            z.writestr(n+'.stl',m)
            sc.export(d/f'E1-{v}.glb')
            read=save_step(d/f'E1-{v}.step',parts)
            for (n,b),(m,q) in itertools.combinations(zip(parts,read),2):
                c=BRepAlgoAPI_Common(b,q);assert c.IsDone()
                vol=volume(c.Shape());s.writerow([v,n,m,round(vol,8)])
                assert abs(vol)<.0001,(n,m,vol)
            print('E1 validated',v,flush=True)
if __name__=='__main__':run()
