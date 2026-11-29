"""Generate local swept clearance boxes and a V2 head-only OpenSCAD retrofit."""
import sys, math
from pathlib import Path
import FreeCAD as A, Part
from FreeCAD import Vector as V
d=Path(__file__).resolve().parent
baseline=Path(sys.argv[1])
out=Path(sys.argv[2])
doc=A.openDocument(str(d/'Maltese-Neck-Interface-V4.FCStd'))
yoke=doc.YawYoke.Shape
patch=(
 ('lower_flange',V(-50,-112,169),100,100,6),
 ('left_ear',V(-50,-112,175),50,100,26),
 ('right_ear',V(0,-112,175),50,100,26),
)
lines=[]
for label,origin,sx,sy,sz in patch:
    shape=yoke.common(Part.makeBox(sx,sy,sz,origin))
    points=[(v.x,v.y+62,v.z-189) for v in shape.tessellate(0.15)[0]]
    lows=[math.inf]*3; highs=[-math.inf]*3
    for p in range(-15,16):
        for r in range(-12,13):
            cp,sp=math.cos(math.radians(p)),math.sin(math.radians(p))
            cr,sr=math.cos(math.radians(r)),math.sin(math.radians(r))
            for x,y,z in points:
                yy=cp*y+sp*z; zz=-sp*y+cp*z
                vec=(cr*x-sr*zz,yy,sr*x+cr*zz)
                for i,v in enumerate(vec):
                    if v<lows[i]:lows[i]=v
                    if v>highs[i]:highs[i]=v
    lo=[math.floor(v-2) for v in lows]; hi=[math.ceil(v+2) for v in highs]
    lines.append(f'            translate({lo})cube({[b-a for a,b in zip(lo,hi)]}); // V4 {label}; +2 mm to sampled envelope')
s=baseline.read_text()
needle='if(view=="camera_detail") box(48,0,-13,70,150,124);'
if s.count(needle)!=1:raise ValueError('Expected original V2 head relief anchor not found')
out.write_text(s.replace(needle,'\n'.join([needle,*lines])))
print(*lines,sep='\n')
