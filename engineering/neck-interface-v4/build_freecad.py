"""Felt Maltese neck-to-torso retrofit, preliminary dimensions in mm.
Run: PYTHONPATH=/usr/lib/freecad-python3/lib /usr/bin/python3 build_freecad.py
"""
from pathlib import Path
import math, csv
import FreeCAD as App
import Part
from FreeCAD import Vector as V
OUT=Path(__file__).resolve().parent
Y=-62
doc=App.newDocument("MalteseNeckInterfaceV4")
def cyl(r,h,z,x=0,y=0):
    return Part.makeCylinder(r,h,V(x,Y+y,z))
def ann(ro,ri,h,z):
    return cyl(ro,h,z).cut(cyl(ri,h+2,z-1))
def box(x,y,z,w,d,h):
    return Part.makeBox(w,d,h,V(x-w/2,Y+y-d/2,z))
def rect(x,y,z,w,d):
    pts=[V(x+i*w/2,Y+y+j*d/2,z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1),(-1,-1)]]
    return Part.makePolygon(pts)
def loft(secs):
    return Part.makeLoft([rect(*p) for p in secs],True,True)
def join(items):
    return items[0].multiFuse(items[1:]).removeSplitter()
def holes(s, coords, r, z0, z1):
    for x,y in coords:s=s.cut(cyl(r,z1-z0,z0,x,y))
    return s
def spin(shape,ang):
    s=shape.copy();s.rotate(V(0,Y,0),V(0,0,1),ang);return s
def sector(a,b,r0,r1,z,h):
    def q(a):return V(-70*math.sin(math.radians(a)),Y+70*math.cos(math.radians(a)),z)
    c=V(0,Y,z)
    return ann(r1,r0,h,z).common(Part.Face(Part.makePolygon([c,q(a),q(b),c])).extrude(V(0,0,h)))
def add(name,shape):
    assert shape.isValid() and shape.Volume>0,name
    o=doc.addObject("Part::Feature",name);o.Shape=shape;return o
# Existing datum: neck pivot (0,-62,189). Replace old stand; 4 added holes in base.
feet=[(x,y) for x in (-50,50) for y in (-14,6)]
bridgebolts=[(x,y) for x in (-30,30) for y in (-11,11)]
retbolts=[(x,y) for x,y in [(-22,0),(22,0),(0,-22),(0,22)]]
frames=[]
for s in (-1,1):
    lower=box(s*52,-4,16,10,33,5)
    upper=box(s*30,0,140,14,32,5)
    upright=loft([(s*52,-4,20,9,12),(s*52,-4,34,9,12),
                  (s*63,-2,46,9,12),(s*59,-32,75,10,12),
                  (s*45,-34,102,10,12),(s*44,-34,112,10,12),
                  (s*30,0,141,12,30)])
    frames.append(holes(holes(join([lower,upright,upper]),[(x,y) for x,y in feet if x*s>0],1.7,15,25),[(x,y) for x,y in bridgebolts if x*s>0],1.7,137,146))
# Split lightening holes are represented by V3 base; included plate is drill template/backer only.
backers=[holes(box(s*49.8,-4,9,8.8,33,2),[(x,y) for x,y in feet if x*s>0],1.7,9,12) for s in (-1,1)]
bridge=holes(box(0,0,145,76,36,5).cut(cyl(19,7,144)),bridgebolts,1.7,144,151)
# Add housing flange sectors outside the bridge center aperture to avoid closing bearing access.
barrel=ann(25,17.5,18,150)
barrel=barrel.cut(cyl(18.5,5,150)).cut(cyl(18.5,8,161))
barrel=holes(barrel,retbolts,1.35,149,169) # M3 pilot concept, not threads
# Lower bearing spans 148–155; bottom retainer is relieved behind it and represented below.
low=holes(ann(25,17.5,1.5,146.5),retbolts,1.6,146,149)
# Bridge bore is 38 mm. Lower retainer is removable from beneath before cartridge installation.
# Separate fixings attach the barrel to the bridge through side-pad material.
# Low retaining ring sits above bridge; bridge has matching lower access plate geometry.
bridge=bridge.cut(ann(25.15,19,1.55,146.45))
# Four retainer screw bores continue through bridge for service access; align final counterbores after hardware selection.
bridge=holes(bridge,retbolts,2.7,144,151)
# Four barrel fixing holes move inward in x so there is metal around them (replace the pilot layout).
fixbolts=[(-19,-12),(-19,12),(19,-12),(19,12)]
bridge=holes(bridge,fixbolts,1.7,144,151)
barrel=holes(barrel,fixbolts,1.35,149,155)
high=holes(ann(25,17.5,1.25,168),retbolts,1.6,167,170)
rings=[ann(18.5,12.5,7,148),ann(18.5,12.5,7,161)]
hubbolts=[(10*math.cos(math.radians(a)),10*math.sin(math.radians(a))) for a in (0,120,240)]
shaft=holes(join([ann(12.5,7,25,145),ann(13.5,7,2,168)]),hubbolts,.8,166,171)
inner_spacer=ann(13.5,12.5,6,155)
# Removable clamp collar around shaft end. Preload/locking detail is deliberately not a fabrication claim.
shaft_collar=ann(13.5,12.5,3.5,144.5)
# Source V2 pivot and yoke ears retained; mounting flange and support pads replaced.
def xshaft(x,y,z,r,l):
    return Part.makeCylinder(r,l,V(x,Y+y,z),V(1,0,0))
yoke_parts=[ann(28,7,4,170),sector(-3,3,23,39,170,4)]
for s in (-1,1):
    foot=box(s*26.5,0,172,12,27,3)
    rise=loft([(s*26.5,0,174,12,27),(s*30.5,0,181,7,21),(s*30.5,0,189,7,13)])
    boss=xshaft(-34 if s<0 else 25,0,189,9,9)
    b=join([foot,rise,boss]).cut(xshaft(-37 if s<0 else 22,0,189,4.6,15))
    yoke_parts.append(b)
yoke=holes(join(yoke_parts),hubbolts,1.1,169,175)
stops=join([sector(a,b,23,39,165,4.4).fuse(sector(a,b,36,39,169,6)) for a,b in [(-40,-34),(34,40)]])
# Represent lower bearing pocket clearance through bridge: Ø37.0 bearing, OD relieved ≈37.2.
bridge=bridge.cut(cyl(19,7,144))
# Geometry groups, not real materials or joint/contact model.
fixed=[bridge,barrel,low,high,stops]
for name,shape in [('LeftUpright',frames[0]),('RightUpright',frames[1]),('LeftBacker',backers[0]),('RightBacker',backers[1]),('Bridge',bridge),('BearingBarrel',barrel),('LowerRetainer',low),('UpperRetainer',high),('YawStops',stops),('LowerBearingEnvelope',rings[0]),('UpperBearingEnvelope',rings[1]),('HollowShaft',shaft),('ShaftClampEnvelope',shaft_collar),('InnerRaceSpacer',inner_spacer),('YawYoke',yoke)]:
    add(name,shape)
doc.recompute()
doc.saveAs(str(OUT/'Maltese-Neck-Interface-V4.FCStd'))
Part.export(doc.Objects,str(OUT/'Maltese-Neck-Interface-V4.step'))
# Direct CAD checks: reasonable operating candidate ±25°, warning margin at ±30°, geometric stops ±31°.
def overlap(a,b):
    if not a.BoundBox.intersect(b.BoundBox):return 0.0
    return a.common(b).Volume
with (OUT/'yaw-cad-sweep.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['yaw_deg','fixed_overlap_mm3','stop_overlap_mm3','stop_gap_mm','fit'])
    for ang in [x/2 for x in range(-66,67)]:
        moved=spin(yoke,ang)
        vs=overlap(moved,stops)
        vo=sum(overlap(moved,o) for o in fixed[:-1])
        gap=moved.distToShape(stops)[0]
        w.writerow([ang,round(vo,6),round(vs,6),round(gap,6),vo+vs<1e-5])
# Export to tessellated meshes for integrated V3 envelope checks.
import Mesh
for name in ('LeftUpright','RightUpright','LeftBacker','RightBacker','Bridge','BearingBarrel','LowerRetainer','UpperRetainer','YawStops','YawYoke','HollowShaft','ShaftClampEnvelope','InnerRaceSpacer'):
    o=doc.getObject(name)
    if __import__("os").environ.get("MALTESE_MESH_DIR"):
        d=Path(__import__("os").environ["MALTESE_MESH_DIR"]);d.mkdir(parents=True,exist_ok=True)
        Mesh.export([o],str(d/(name+'.stl')))
# Lower base pilot positions, section screening, and imposed-motion stress assumptions.
with (OUT/'load-screen.csv').open('w') as f:
    w=csv.writer(f); w.writerow(['case','head_kg','offset_mm','design_g','force_N','moment_Nm','bearing_couple_each_N','bolt_tension_pair_share_each_N','shaft_normal_MPa'])
    I=math.pi*(25**4-14**4)/64
    for label,m,e,g in [('nominal',.25,45,1),('design',.25,45,3),('sensitivity',.4,65,3),('handling_nonrated',1,65,3)]:
        F=m*9.80665*g; M=F*e
        w.writerow([label,m,e,g,round(F,4),round(M/1000,5),round(M/13,4),round(M/20/2,4),round(M*12.5/I,5)])
