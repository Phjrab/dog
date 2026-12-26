"""One complete R2 thermal print skin, preserving the original 3MF build trees."""
import csv,hashlib,io,sys,zipfile
from pathlib import Path
import numpy as np
import trimesh
HERE=Path(__file__).resolve().parent
V5=HERE.parent
sys.path[:0]=[str(V5/'shell'),str(V5/'design')]
from pack import read_3mf,LABEL
from geometry import solid

def files():
    for n in ['01-face','02-crown','03-chest','05-tail']:
        p=V5/'shell/print'/(n+'.3mf')
        yield 'main/panels/'+p.name,p
    for n in ['04-back-vented','intake','left','right']:
        p=V5/'thermal/print'/(n+'.3mf')
        yield ('main/panels/' if n.startswith('04-') else 'main/ducts/')+p.name,p
    p=V5/'optics/print-01-face-flared.3mf'
    yield 'optional/replace-01/'+p.name,p
    for name,prefix in [('mount','print'),('pad','B-print')]:
        with zipfile.ZipFile(V5/'shell'/(name+'-parts.zip')) as z:
            for key in z.namelist():
                if key.startswith(prefix+'/'):
                    yield 'main/mounts/'+Path(key).name,z.read(key)
def run():
    rows=[]
    data={}
    total=np.zeros(4)
    for key,source in files():
        raw=source if isinstance(source,bytes) else source.read_bytes()
        data[key]=raw
        mesh=read_3mf(source) if key.endswith('3mf') else {0:trimesh.load_mesh(io.BytesIO(raw),file_type='stl')}
        all_mesh=trimesh.util.concatenate(list(mesh.values()))
        if not all_mesh.is_volume or abs(all_mesh.bounds[0][2])>.005 or all_mesh.extents.max()>256.:
            raise ValueError((key,all_mesh.bounds))
        for index,m in mesh.items():
            if not m.is_volume or m.volume<=0:raise ValueError(key)
            for j,b in mesh.items():
                if index<j and abs((solid(m)^solid(b)).volume())>.001:raise ValueError((key,index,j))
            if key.startswith('main/'):
                total[index]+=m.volume*.0012
            rows.append([key,index+1,*LABEL[index],len(m.faces),*np.round(all_mesh.extents,4),
                         round(m.volume,5),round(m.volume*.0012,4),hashlib.sha256(raw).hexdigest()])
        print(key,all_mesh.extents.round(2))
    assert len([k for k in data if k.startswith('main/')])==14 and len(data)==15
    with (HERE/'print-list.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['file','filament','name','sRGB','triangles','span_X','span_Y','span_Z','net_mm3','mass_at_1p2_g','sha256'])
        w.writerows(sorted(rows))
    print('total',total,total.sum())
    if (HERE/'PRINT.ko.md').exists():
        for name in ('PRINT.ko.md','print-list.csv'):data[name]=(HERE/name).read_bytes()
        data['guide/panels.png']=(V5/'shell/exploded.png').read_bytes()
        data['guide/airflow.png']=(V5/'thermal/view/airflow.png').read_bytes()
        dest=HERE/'R2-Maltese-4color.zip'
        with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,raw in sorted(data.items()):
                z.writestr(name,raw)
        with zipfile.ZipFile(dest) as z:
            assert not z.testzip() and sorted(z.namelist())==sorted(data)
            for key,raw in data.items():assert raw==z.read(key)
if __name__=='__main__':run()
