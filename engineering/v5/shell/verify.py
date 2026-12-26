"""Strict lib3mf import, closed components, dimensions, material labels and STL replay."""
import csv
import io
import zipfile
from pathlib import Path

import lib3mf
import numpy as np
import trimesh
from pack import HERE, LABEL

def validate():
    with (HERE/'panels.csv').open() as f:
        records=list(csv.DictReader(f))
    wrapper=lib3mf.get_wrapper()
    notes=[]
    count=0
    with zipfile.ZipFile(HERE/'aligned-stl.zip') as z:
        if z.testzip() or len(z.namelist())!=len(records):
            raise ValueError('Invalid STL set')
        for mode in ('print','felt'):
            for path in sorted((HERE/mode).glob('*.3mf')):
                model=wrapper.CreateModel()
                reader=model.QueryReader('3mf')
                reader.SetStrictModeActive(True)
                reader.ReadFromFile(str(path))
                if reader.GetWarningCount() or model.GetBuildItems().Count()!=1:
                    raise ValueError(path.name)
                selected=[r for r in records if r['variant']==mode and r['panel']==path.stem]
                bb=model.GetOutbox()
                lo,hi=np.array(bb.MinCoordinate),np.array(bb.MaxCoordinate)
                if abs(lo[2])>.001 or lo.min() < -.001 or hi.max()>256.001:
                    raise ValueError(f'Bounds error {lo} {hi}')
                meshes=model.GetMeshObjects()
                if meshes.Count()!=len(selected):
                    raise ValueError('Material count')
                for r in selected:
                    if not meshes.MoveNext():
                        raise ValueError('Missing material')
                    obj=meshes.GetCurrentMeshObject()
                    pid,idx,exists=obj.GetObjectLevelProperty()
                    group=model.GetBaseMaterialGroupByID(pid)
                    c=group.GetDisplayColor(idx)
                    rgb='#{:02X}{:02X}{:02X}'.format(c.Red,c.Green,c.Blue)
                    if not exists or group.GetName(idx)!=r['material'] or rgb!=r['sRGB']:
                        raise ValueError('Material metadata')
                    if not obj.IsValid() or not obj.IsManifoldAndOriented() or obj.GetTriangleCount()!=int(r['triangles']):
                        raise ValueError('Unavailable or invalid geometry')
                    prefix=f"{mode}/{path.stem}/{path.stem}_{int(r['slot']):02d}_{r['material']}"
                    t=trimesh.load_mesh(io.BytesIO(z.read(prefix+'.stl')),file_type='stl')
                    if not t.is_volume or abs(t.volume-float(r['solid_mm3']))>.03:
                        raise ValueError(prefix)
                    count+=1
                notes.append([mode,path.name,len(selected),reader.GetWarningCount(),*np.round(hi-lo,3)])
    if len(notes)!=10 or count!=15:
        raise ValueError('Missing plates')
    with (HERE/'print-checks.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(('variant','file','verified_meshes','lib3mf_strict_warnings','x_mm','y_mm','z_mm'))
        w.writerows(notes)
    print(f'{len(notes)} files and {count} matched materials validated.')

if __name__=='__main__':
    validate()
