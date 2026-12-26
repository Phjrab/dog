"""Read-back test of the complete Y1 subassembly and individual physical mock-ups."""
from itertools import combinations
import io
import csv
import zipfile
import trimesh
from upgrade import HERE, V5, DRIVE, SADDLE, SPINE, upgrade
from frame import to_tri
from export import build, save_step, bounds, volume, BRepAlgoAPI_Common
import eco

def run():
    source=eco.merged('BP')
    parts=upgrade(source)
    changed={k:p for k,p in parts.items() if p is not source.get(k)}
    refs=(DRIVE,'Yaw_race','C1_PWM_dock','H1_release_1','H1_release_2')
    group={**changed,**{name:parts[name] for name in refs}}
    solids={k:build(p) for k,p in group.items()}
    check=save_step(HERE/'Y1-assembly.step',solids)
    frames={k:p for k,p in changed.items() if p.kind=='frame'}
    save_step(HERE/'Y1-structure.step',{k:solids[k] for k in frames})
    with (HERE/'parts.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['part','type','x1','y1','z1','x2','y2','z2','step_mm3'])
        for k,obj in zip(group,check):
            kind='structure' if k in frames else 'hardware' if k in changed else 'unchanged'
            w.writerow([k,kind,*bounds(obj),round(volume(obj),6)])
    with (HERE/'step-pairs.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['first','second','overlap_mm3'])
        for (k,obj),(m,target) in combinations(zip(group,check),2):
            op=BRepAlgoAPI_Common(obj,target)
            if not op.IsDone() or abs(volume(op.Shape()))>.0001:
                raise ValueError((k,m))
            w.writerow([k,m,round(abs(volume(op.Shape())),7)])
    def save(label,objects):
        with zipfile.ZipFile(HERE/label,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for k,s in objects.items():
                raw=to_tri(s).export(file_type='stl')
                mesh=trimesh.load_mesh(io.BytesIO(raw),file_type='stl')
                if mesh.body_count!=1 or not mesh.is_volume:
                    raise ValueError(k)
                z.writestr(k+'.stl',raw)
    structure={k:p.m for k,p in frames.items()}
    save('Y1-structure-stl.zip',structure)
    coupon={k:m for k,m in structure.items() if k!=SPINE}
    coupon['TEST_spine_top_only']=structure[SPINE].trim_by_plane((0.,0.,1.),121.)
    coupon['TEST_dummy_MG92B']=parts[DRIVE].m
    save('Y1-fit-test-stl.zip',coupon)
    print(len(solids),'solids,',len(frames),'structures,',len(coupon),'test parts')
if __name__=='__main__':
    run()
