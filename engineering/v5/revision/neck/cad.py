"""Write a named H1 STEP, one STEP per catalog item and a reference GLB."""
from upgrade import HERE,upgrade,eco,build,Input
from frame import to_tri,np,trimesh
from export import save_step,volume,bounds,COLORS,BRepAlgoAPI_Common
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from tempfile import TemporaryDirectory
import csv


def head():
    original=eco.merged('BP')
    parts=upgrade(original)
    group=eco.modules_for('BP')['H1']
    return {k:p for k,p in parts.items() if k not in original or k in group}


def run():
    models=head()
    shapes={};scene=trimesh.Scene()
    with (HERE/'catalog.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['part','role','parent','input_rotation','xmin','ymin','zmin','xmax','ymax','zmax','cad_mm3','mesh_mm3'])
        for n,p in models.items():
            b=shapes[n]=build(p)
            tag=('pitch x -4' if p.axis=='X' else 'roll x -2') if isinstance(p,Input) else ''
            w.writerow([n,p.kind,p.group,tag,*bounds(b),round(volume(b),6),round(p.m.volume(),6)])
            tri=to_tri(p.m)
            assert tri.is_volume and tri.body_count==1,n
            tri.visual.face_colors=[*bytes.fromhex(COLORS[p.kind]),255]
            tri.apply_transform(np.array([[.001,0,0,0],[0,0,.001,0],[0,-.001,0,0],[0,0,0,1]]))
            scene.add_geometry(tri,node_name=n,geom_name=n)
    scene.export(HERE/'H1-N1.glb')
    assert len(trimesh.load_scene(HERE/'H1-N1.glb').geometry)==len(models)
    read=save_step(HERE/'H1-N1.step',shapes)
    print('Assembly reread',len(read),flush=True)
    with TemporaryDirectory() as work, ZipFile(HERE/'H1-N1-parts.zip','w',compression=ZIP_DEFLATED) as zipf:
        for n,b in shapes.items():
            p=Path(work)/(n+'.step')
            save_step(p,{n:b})
            zipf.write(p,p.name)
        zipf.write(HERE/'catalog.csv','catalog.csv')
    print('Individual export complete',flush=True)
    boxes={n:bounds(b) for n,b in zip(shapes,read)}
    fails=[]
    with (HERE/'step-pairs.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['part_a','part_b','test','common_mm3'])
        for (n,b),(k,c) in combinations(zip(shapes,read),2):
            u,v=boxes[n],boxes[k]
            if any(u[i]>v[i+3]+.001 or v[i]>u[i+3]+.001 for i in range(3)):
                w.writerow([n,k,'disjoint bounds',0]);continue
            op=BRepAlgoAPI_Common(b,c)
            assert op.IsDone(),(n,k)
            value=abs(volume(op.Shape()))
            w.writerow([n,k,'BRep common',round(value,8)])
            if value>1e-4:fails.append((n,k,value))
    print('Interference',fails,flush=True)
    assert not fails


if __name__=='__main__':run()
