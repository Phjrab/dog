"""Write the revised envelope assembly and replacement parts, read back all STEP solids."""
import csv
import io
import zipfile
from itertools import combinations
import numpy as np
import trimesh
from upgrade import HERE, BOARD, CRADLE, DOCK, upgrade
import eco
from frame import to_tri
from export import build, save_step, BRepAlgoAPI_Common, COLORS, bounds, volume

def run():
    source=eco.merged('BP')
    revised=upgrade(source)
    cad={}
    changes={}
    printable={}
    scene=trimesh.Scene()
    with (HERE/'parts.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['part','kind','status','x_min','y_min','z_min','x_max','y_max','z_max','step_volume_mm3'])
        for k,p in revised.items():
            print(k,flush=True)
            s=cad[k]=build(p)
            changed=source.get(k) is not p
            if changed and k!=BOARD:
                changes[k]=s
                if p.kind=='frame':
                    printable[k]=s
            state='envelope_only' if k==BOARD else ('added' if k not in source else ('revised' if changed else 'original'))
            w.writerow([k,p.kind,state,*bounds(s),round(volume(s),6)])
            m=to_tri(p.m)
            color=COLORS[p.kind]
            if k in printable:color='B87829' if 'clip' in k else '166D65'
            if changed and p.kind=='joint':color='C55A37'
            m.visual.face_colors=[*bytes.fromhex(color),255]
            m.apply_transform(np.array([[.001,0,0,0],[0,0,.001,0],[0,-.001,0,0],[0,0,0,1]]))
            scene.add_geometry(m,node_name=k,geom_name=k)
    scene.export(HERE/'E1-BP-R1.glb')
    if len(trimesh.load_scene(HERE/'E1-BP-R1.glb').geometry)!=len(cad):
        raise ValueError('Lost GLB components')
    reloaded=save_step(HERE/'E1-BP-R1.step',cad)
    save_step(HERE/'C1-R1-replacements.step',changes)
    save_step(HERE/'C1-R1-structure.step',printable)
    with zipfile.ZipFile(HERE/'C1-R1-structure-stl.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for name in printable:
            raw=to_tri(revised[name].m).export(file_type='stl')
            m=trimesh.load_mesh(io.BytesIO(raw),file_type='stl')
            if not m.is_volume or m.body_count!=1:
                raise ValueError(name)
            z.writestr(name+'.stl',raw)
    with (HERE/'step-pairs.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['a','b','common_mm3'])
        for (a,s),(b,t) in combinations(zip(cad,reloaded),2):
            c=BRepAlgoAPI_Common(s,t)
            if not c.IsDone():
                raise ValueError((a,b,'STEP boolean failed'))
            vol=abs(volume(c.Shape()))
            w.writerow([a,b,round(vol,8)])
            if vol>.0001:
                raise ValueError((a,b,vol))
    print('Verified:',len(cad),len(changes),len(printable),flush=True)

if __name__=='__main__':
    run()
