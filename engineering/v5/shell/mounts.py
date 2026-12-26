"""Open-sided bonds and drive sockets for the two replaceable covers, mm.

These are trial interfaces. Small positive gaps reserve room for fitting and
bond pads. Their assumed strength and torque transmission need bench tests.
"""
import io
import csv
import sys
import zipfile

import numpy as np
import trimesh

from build import OUT, HERE, solid, combine, block, cyl, to_tri, move, PIVOT, TAIL
from build import head_layers, tail_layers

sys.path.insert(0,str(HERE.parent/'design'))
from frame import assembly


def slab(x1,x2,y1,y2,z1,z2):
    return block(((x1+x2)*.5,(y1+y2)*.5,(z1+z2)*.5),(x2-x1,y2-y1,z2-z1))

def head_bridge(inside):
    # Overhead shoe for the 30x4 crossbar. 0.30 mm lateral reserve per face.
    cap=slab(-17.6,17.6,-98.6,-89.4,229.5,239.2)
    bridge=slab(-5,5,-127,-93,236.5,241.2)
    pad=slab(-11.5,11.5,-147,-123.8,233,248)
    # The pad follows the shell's interior. Offset along Y for an adhesive layer.
    pad=pad ^ inside.translate((0,.40,0))
    # B0520, facing -Y. Nominal housing 15 x 19.5 mm, 11 mm deep
    # (depth split, lens and lead geometry are assumptions in design/frame.py).
    # Side and top rails terminate before the curved cheek of the felt liner.
    inner_wall=slab(17.6,19.7,-115.2,-102.4,224.75,249.05)
    outer_wall=slab(35.5,37.5,-112.4,-102.4,224.75,249.05)
    roof=slab(17.6,37.5,-112.4,-102.4,247.05,249.05)
    sill=slab(17.6,37.5,-116.8,-102.4,224.75,226.75)
    # A low stop supports the rectangular housing outside the lens barrel.
    # The optical path stays open, with no annular obstruction at the front.
    stop=slab(17.6,37.5,-116.8,-114.8,225.2,231.2)
    feet=combine(slab(17.6,22.2,-116.8,-114.8,230.,233.7),
                 slab(33.,37.5,-116.8,-114.8,230.,233.7))
    # Keep an unobstructed rearward extraction path for the attached cable.
    lead=slab(24.5,30.7,-107.75,-88.,210.,229.)+cyl((27.6,-107.75,219.),2,3.1,20.,48)
    # Paired lugs for a removable back strap. The rear stays accessible.
    lugs=combine(slab(14.2,19.,-109.,-105.5,235.,244.),
                 slab(36.,40.9,-109.,-105.5,235.,244.))
    slots=combine(slab(15.9,17.3,-110.,-104.5,237.,242.),
                  slab(37.8,39.2,-110.,-104.5,237.,242.))
    tab=slab(14.,19.,-106.,-95.5,230.3,235.5)
    brace=slab(4.,19.3,-113.5,-110.5,236.5,241.2)
    void=slab(-15.3,15.3,-96.3,-91.7,220.,236.3)
    combined=combine(cap,bridge,pad,inner_wall,outer_wall,roof,sill,stop,feet,lugs,tab,brace)
    return combined-combine(lead,slots,void)

def tail_socket(inside):
    # Slip-on socket with a transverse pilot suitable for checking clamp access.
    boss=cyl((52.,124.,69.),2,5.7,12.,60)
    bore=cyl((52.,124.,65.15),2,3.20,14.3,60)
    pilot=cyl((52.,119.,67.5),1,1.25,6.5,28)
    pad=slab(45,59,134,153,70,84)
    rib=slab(49.,55.,125.,136.,70.,76.)
    bonded=(pad+rib)^inside.translate((0,-.43,0))
    return (boss+bonded)-combine(bore,pilot)

def save_part(obj, prefix):
    pieces=obj.decompose()
    print(prefix,'solids',[round(p.volume(),3) for p in pieces])
    if len(pieces)!=1:
        raise ValueError(prefix)
    path=OUT/(prefix+'-mount.stl')
    m=obj.simplify(.008)
    to_tri(m).export(path)
    read=trimesh.load_mesh(path)
    if not read.is_volume or read.body_count!=1:
        raise ValueError(prefix)
    return solid(read)

def rows_for(mode, mounts):
    shells={name:solid(trimesh.load_mesh(OUT/f'{mode}-{name}.stl')) for name in ('body','head','tail')}
    records=[]
    for kind,obj in mounts.items():
        for variant in 'AB':
            frame=assembly(variant)
            checks={name:p.m for name,p in frame.items()}
            checks.update(shells)
            for name,other in checks.items():
                vol=(obj^other).volume()
                gap=obj.min_gap(other,3.)
                if gap<3.:
                    print(mode,kind,variant,name,round(vol,5),round(gap,4),flush=True)
                records.append((mode,kind,variant,name,round(vol,6),round(gap,5)))
    return records

def export_kit():
    """Place each trial socket separately on the same bed origin as the panels."""
    with zipfile.ZipFile(HERE/'mount-parts.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for mode in ('print','felt'):
            for name,angle in [('head',-90.),('tail',0.)]:
                p=OUT/f'{mode}-{name}-mount.stl'
                raw=trimesh.load_mesh(p)
                plate=solid(raw).rotate([angle,0,0])
                xl,yl,zl,xh,yh,zh=plate.bounding_box()
                part=to_tri(plate.translate((128-(xl+xh)/2,128-(yl+yh)/2,-zl)))
                data=part.export(file_type='stl')
                check=trimesh.load_mesh(io.BytesIO(data),file_type='stl')
                if not check.is_volume or check.body_count!=1 or abs(raw.volume-check.volume)>.03:
                    raise ValueError('Unusable STL for '+p.name)
                if abs(check.bounds[0,2])>.001 or np.min(check.bounds)<-.001 or np.max(check.bounds)>256.001:
                    raise ValueError('Outside bed '+p.name)
                print(p.name,'bed spans',np.round(check.extents,3))
                z.writestr(f'{mode}/{p.name}',data)

def build_mounts():
    head,tail=head_layers(),tail_layers()
    records=[]
    weights=[]
    for mode,lvl in [('print',-1.2),('felt',-3.7)]:
        mounts={'head':save_part(head_bridge(head[lvl]),mode+'-head'),
                'tail':save_part(tail_socket(tail[lvl]),mode+'-tail')}
        records.extend(rows_for(mode,mounts))
        for kind,obj in mounts.items():
            weights.append((mode,kind,round(obj.volume(),3),round(obj.volume()*.0012,3)))
    with (HERE/'mount-fit.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['variant','socket','frame','other_part','intersection_mm3','gap_capped_at_3_mm'])
        w.writerows(records)
    print('mass model',weights)
    if any(abs(r[-2])>1.e-5 or r[-1]<=0. for r in records):
        raise ValueError('Interference requires review')
    export_kit()

if __name__=='__main__':
    build_mounts()
