"""Create mm mechanical drawings. Requires ezdxf. No traces, footprints or fabrication package."""
import csv
import math
from pathlib import Path
from itertools import product, combinations
import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment

ROOT = Path(__file__).resolve().parent
HOLES = list(product((-32,32),(-14,14)))
RADIUS = 1.4
KEEP = 3.5
# Geometric blocks only. Every coordinate is relative to the board centre.
ZONES = [
    ('J1/J2','SYS I/O',-35,-9,-23,9),
    ('P1','eFuse',-22,-16,-11,0),
    ('M1','SMBus',-22,1,-11,16),
    ('U1','12V BUCK-BOOST',-10,-2,17,16),
    ('U2','5V BUCK',-10,-16,10,-3),
    ('M2','MCU / TTL',11,-16,26,-3),
    ('P2','CUT',18,-2,26,16),
    ('J3','12V',27,0.5,35,9),
    ('J4','5V',27,-9,35,-0.5)
]


def check_zones():
    for _, _, a,b,c,d in ZONES:
        assert -36<a<c<36 and -18<b<d<18
        for x,y in HOLES:
            assert math.hypot(max(0,a-x,x-c),max(0,b-y,y-d))>KEEP
    for z1,z2 in combinations(ZONES,2):
        a,b,c,d = z1[2:]
        k,l,m,n = z2[2:]
        assert c<k or m<a or d<l or n<b


def draw(zones=False):
    doc=ezdxf.new('R2010', units=units.MM)
    doc.header['$MEASUREMENT']=1
    ms=doc.modelspace()
    for name,color in [('BOARD',7), ('NPTH',3), ('NO_PARTS',1), ('STUDY',4), ('NOTES',2)]:
        doc.layers.add(name, color=color)
    def rect(a,b,c,d,layer):
        ms.add_lwpolyline([(a,b),(c,b),(c,d),(a,d)],close=True,dxfattribs={'layer':layer})
    def word(text,x,y,h=1.3):
        ms.add_text(text,height=h,dxfattribs={'layer':'NOTES'}).set_placement(
            (x,y),align=TextEntityAlignment.MIDDLE_CENTER)
    rect(-36,-18,36,18,'BOARD')
    for x,y in HOLES:
        ms.add_circle((x,y),RADIUS,dxfattribs={'layer':'NPTH'})
        if zones:
            ms.add_circle((x,y),KEEP,dxfattribs={'layer':'NO_PARTS'})
    if zones:
        for k,v,a,b,c,d in ZONES:
            rect(a,b,c,d,'STUDY')
            word(k,(a+c)/2,(b+d)/2+1.3,1.2)
            word(v,(a+c)/2,(b+d)/2-1.3,1.1)
        word('V5   /   72 x 36 mm   /   4 x NPTH D2.8   /   TOP',0,22,1.7)
        word('CONCEPT ONLY    -    NO ROUTING OR FOOTPRINTS',0,-22,1.4)
    doc.set_modelspace_vport(height=60,center=(0,0))
    dest=ROOT/('pdb-zones.dxf' if zones else 'pdb-outline.dxf')
    doc.saveas(dest)
    source=ezdxf.readfile(dest)
    assert not source.audit().has_errors and source.units==units.MM
    shapes=source.modelspace()
    outlines=shapes.query('LWPOLYLINE[layer=="BOARD"]')
    assert len(outlines)==1 and outlines[0].closed
    assert list(outlines[0].get_points('xy'))==[(-36,-18),(36,-18),(36,18),(-36,18)]
    holes=shapes.query('CIRCLE[layer=="NPTH"]')
    assert len(holes)==4 and {tuple(h.dxf.center.xy)[:2] for h in holes}==set(HOLES)
    assert all(h.dxf.radius==RADIUS for h in holes)
    print(dest.name, 'read back OK', len(shapes),'entities')


if __name__=='__main__':
    check_zones()
    draw()
    draw(True)
    with (ROOT/'pdb-zones.csv').open('w', newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['block','function','xmin_mm','ymin_mm','xmax_mm','ymax_mm','width_mm','depth_mm'])
        for z in ZONES:
            writer.writerow([*z,z[4]-z[2],z[5]-z[3]])
