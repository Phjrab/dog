"""Single-build 3MF per panel with Core base materials. All matching STLs retain alignment."""
import csv
import itertools
import math
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import trimesh

from build import HERE, OUT, WORK, HEAD_SEAM, BODY_SEAM, TAIL_SLOPE, solid, source, combine, cyl, ball, to_tri

LABEL = [('Ivory','#F6F0DE'), ('Buttercream','#E8CB99'), ('Espresso','#30201D'), ('Graphite','#201E23')]
CORE = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
CT = b"""<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>"""
RELS = b"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>"""

def write_3mf(dest,parts):
    rows=['<?xml version="1.0" encoding="UTF-8"?>',
          f'<model xmlns="{CORE}" unit="millimeter" xml:lang="en-US">',
          f'<metadata name="Title">{dest.stem}</metadata>',
          '<metadata name="Description">Maltese V5 panel. Keep component coordinates. Assign filament by component.</metadata>',
          '<resources><basematerials id="1">']
    for name,color in LABEL:
        rows.append(f'<base name="{name}" displaycolor="{color}FF"/>')
    rows.append('</basematerials>')
    for i, (slot,t) in enumerate(parts.items(),2):
        rows.append(f'<object id="{i}" type="model" name="{slot+1:02d}_{LABEL[slot][0]}" pid="1" pindex="{slot}"><mesh><vertices>')
        rows.extend(f'<vertex x="{x:.10f}" y="{y:.10f}" z="{z:.10f}"/>' for x,y,z in t.vertices)
        rows.append('</vertices><triangles>')
        rows.extend(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a,b,c in t.faces)
        rows.append('</triangles></mesh></object>')
    rows.append(f'<object id="99" type="model" name="{dest.stem}"><components>')
    rows.extend(f'<component objectid="{i}"/>' for i in range(2,len(parts)+2))
    rows.append('</components></object></resources><build><item objectid="99"/></build></model>')
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml',CT)
        z.writestr('_rels/.rels',RELS)
        z.writestr('3D/3dmodel.model','\n'.join(rows))
    # Reopen using a separate parser to verify physical scale and orientation.
    decoded=read_3mf(dest)
    if len(decoded)!=len(parts) or not all(m.is_volume for m in decoded.values()):
        raise ValueError('3MF component topology '+dest.name)
    if abs(sum(m.volume for m in decoded.values())-sum(m.volume for m in parts.values()))>0.001:
        raise ValueError('3MF component geometry '+dest.name)


def read_3mf(path):
    res={}
    tag="{"+CORE+"}"
    with zipfile.ZipFile(path) as z:
        if z.testzip() or not {'_rels/.rels','[Content_Types].xml','3D/3dmodel.model'} <= set(z.namelist()):
            raise ValueError("bad 3MF package")
        root=ET.fromstring(z.read('3D/3dmodel.model'))
        if root.get('unit')!='millimeter':
            raise ValueError("3MF units")
        target=root.find(tag+'build').find(tag+'item').get('objectid')
        resources=root.find(tag+'resources')
        entries={obj.get('id'):obj for obj in resources.findall(tag+'object')}
        palette=resources.find(tag+'basematerials')
        for component in entries[target].find(tag+'components'):
            obj=entries[component.get('objectid')]
            idx=int(obj.get('pindex'))
            if palette[idx].get('displaycolor')!=LABEL[idx][1]+'FF' or obj.get('pid')!=palette.get('id'):
                raise ValueError("3MF material index")
            mesh=obj.find(tag+'mesh')
            vertices=[[float(v.get(x)) for x in ('x','y','z')] for v in mesh.find(tag+'vertices')]
            faces=[[int(v.get(x)) for x in ('v1','v2','v3')] for v in mesh.find(tag+'triangles')]
            res[idx]=trimesh.Trimesh(vertices,faces,process=False)
    return res

def grow(reference,scale):
    origin=np.asarray(reference.bounding_box()).reshape(2,3).mean(axis=0)
    return reference.translate(-origin).scale((scale,)*3).translate(origin)

def ink():
    # Project a mouth ribbon onto both sides of the front panel. It is printed flush.
    strokes=[]
    for path in [[(0,217),(0,210),(-3,207),(-8,206),(-16,208)],
                 [(0,210),(3,207),(8,206),(16,208)]]:
        posts=[cyl((x,-145.,z),1,.96,54.,16) for x,z in path]
        strokes.extend((a+b).hull() for a,b in zip(posts,posts[1:]))
    return combine(*strokes,grow(source('nose'),1.08))

def partition(panel,name):
    colors={}
    remaining=panel
    if name=='01-face':
        dark,remaining=remaining.split(ink())
        eyes=combine(cyl((27.6,-132.,239.15),1,9.8,54.,64),cyl((-27.,-132.,239.),1,9.8,54.,64))
        eyes,remaining=remaining.split(eyes)
        colors[2]=eyes
        colors[3]=dark
    if name in ('01-face','02-crown'):
        ears=combine(grow(source('earL'),1.08),grow(source('earR'),1.08))
        colors[1],remaining=remaining.split(ears)
    elif name=='05-tail':
        colors[1],remaining=remaining.split_by_plane((-1,0,0),-34.)
    return {0:remaining,**dict(sorted(colors.items()))}

def panels(mode):
    def read(part):
        return solid(trimesh.load_mesh(OUT/f'{mode}-{part}.stl'))
    for part,seam,names in [('head',HEAD_SEAM,['01-face','02-crown']),('body',BODY_SEAM,['03-chest','04-back'])]:
        both=read(part)
        halves=both.split_by_plane((0,-1,0),-seam)
        if abs(sum(p.volume() for p in halves)-both.volume())>.001:
            raise ValueError('split volume mismatch')
        for name,p,angle in zip(names,halves,(-90.,90.)):
            yield name,p,angle
    yield '05-tail',read('tail'),math.degrees(math.atan2(1.,TAIL_SLOPE))

def oriented(p,angle,offset):
    return p.rotate([angle,0,0]).translate(offset)

def prepare(mode,dest):
    report=[]
    dest.mkdir(exist_ok=True)
    for name,panel,angle in panels(mode):
        xl,yl,zl,xh,yh,zh=panel.rotate([angle,0,0]).bounding_box()
        shift=np.array([-(xl+xh)*.5+128.,-(yl+yh)*.5+128.,-zl])
        print(mode,name,'panel dimensions',np.round([xh-xl,yh-yl,zh-zl],2),flush=True)
        parts=partition(panel,name) if mode=='print' else {0:panel}
        if abs(sum(p.volume() for p in parts.values()) - panel.volume()) > .001:
            raise ValueError('color volume mismatch')
        for a,b in itertools.combinations(parts.values(),2):
            if abs((a^b).volume())>.001:
                raise ValueError('color overlap')
        meshes={}
        for slot,m in parts.items():
            t=to_tri(oriented(m,angle,shift))
            if not t.is_volume:
                raise ValueError('component is not closed')
            meshes[slot]=t
            filename=f'{name}_{slot+1:02d}_{LABEL[slot][0]}.stl'
            data=t.export(file_type='stl')
            file=WORK/'inspect.stl'
            file.write_bytes(data)
            decoded=trimesh.load_mesh(file)
            if not decoded.is_volume:
                # Binary STL uses float32. If two distinct vertices round to one,
                # remove only triangles with repeated vertex indices, then re-open.
                decoded.update_faces(np.min(np.diff(np.sort(decoded.faces,axis=1),axis=1),axis=1)>0)
                data=decoded.export(file_type='stl')
                file.write_bytes(data)
                decoded=trimesh.load_mesh(file)
            stls.writestr(f'{mode}/{name}/{filename}',data)
            if abs(decoded.volume-t.volume)>.03:
                raise ValueError('STL volume discrepancy '+filename)
            print('  ',slot+1,round(t.volume),decoded.is_volume,len(m.decompose()),[round(i.volume()) for i in m.decompose()][:12],flush=True)
            if not decoded.is_volume:
                raise ValueError('STL collapsed face '+filename)
            vals=[xh-xl,yh-yl,zh-zl,angle,*shift,t.volume,t.volume*.0012]
            report.append([mode,name,slot+1,*LABEL[slot],len(t.faces),*[round(float(x),5) for x in vals]])
        write_3mf(dest/f'{name}.3mf',meshes)
    return report

if __name__=='__main__':
    rows=[]
    with zipfile.ZipFile(HERE/'aligned-stl.zip','w',zipfile.ZIP_DEFLATED) as stls:
        for mode in ('print','felt'):
            rows.extend(prepare(mode,HERE/mode))
    with (HERE/'panels.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['variant','panel','slot','material','sRGB','triangles','span_x_mm','span_y_mm','span_z_mm','rotate_x_deg','shift_x_mm','shift_y_mm','shift_z_mm','solid_mm3','estimated_g_at_1.20'])
        writer.writerows(rows)
