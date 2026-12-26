"""N1 serviceable E1 head. All dimensions in assembly mm, no changes to eco.py.

upgrade(eco.merged("BP")) returns the complete replacement parts dictionary.
Use build(part) for both the new gear profiles and all standard solids.
"""
from __future__ import annotations
import math
from pathlib import Path
import sys
from functools import lru_cache
import numpy as np

HERE=Path(__file__).resolve().parent
V5=HERE.parents[1]
sys.path.insert(0,str(V5/'design'))
import eco, interfaces
from frame import Node, Part, box, pipe, PIVOT, move, md

MODULE=.4
PRESSURE=math.radians(20.)
BACKLASH=.10  # nominal circular backlash of each mesh in mm, shared equally
# shaft, teeth, axial min/max, shaft center, input?
GEARS={
    'Pitch_input': ('X',20,6.35,10.60,(0.,-62.,209.),True),
    'Pitch_wheel': ('X',80,6.6,10.25,(0.,-62.,189.),False),
    'Roll_pinion': ('Y',30,-88.,-84.,(0.,0.,207.),True),
    'Roll_wheel': ('Y',60,-88.,-84.,(0.,0.,189.),False),
}


def involute(r, base):
    t=math.sqrt(max(0.,(r/base)**2-1.))
    return t-math.atan(t)


@lru_cache(None)
def teeth(count,input_gear):
    """Periodic polygon. Ordered exact involute samples, radial root relief, circular tips."""
    rp=MODULE*count/2
    rb=rp*math.cos(PRESSURE)
    # Equal and opposite profile shifts thicken the small pitch pinion's web.
    xi={20:.5,80:-.5}.get(count,0.)
    root=rp-(1.25-xi)*MODULE
    tip=rp+(1.+xi)*MODULE
    low=max(rb,root)
    half=math.pi/(2*count)-BACKLASH/(4*rp)+2*xi*math.tan(PRESSURE)/count
    pitch=2*math.pi/count
    phase=(-math.pi/2+pitch/2) if input_gear else math.pi/2
    def arc(r):
        return half+involute(rp,rb)-involute(r,rb)
    flank=np.sqrt(rb*rb+np.linspace(math.sqrt(max(0.,low**2-rb**2)),math.sqrt(tip**2-rb**2),9)**2)
    if root<rb:
        flank=np.r_[root,flank]
    assert 0 < arc(tip) < half < arc(low) < pitch/2
    line=[]
    def put(r,theta):
        line.append((r*math.cos(theta),r*math.sin(theta)))
    for i in range(count):
        q=phase+i*pitch
        for r in flank:put(r,q-arc(r))
        for t in np.linspace(-arc(tip),arc(tip),4)[1:-1]:put(tip,q+t)
        for r in reversed(flank):put(r,q+arc(r))
        for t in np.linspace(arc(root),pitch-arc(root),4)[1:-1]:put(root,q+t)
    return np.array(line)


def xrod(a,b,r,y=-62,z=189,n=64):return pipe((a,y,z),(b,y,z),r,n)
def yrod(a,b,r,x=0,z=189,n=64):return pipe((x,a,z),(x,b,z),r,n)
def block(x0,x1,y0,y1,z0,z1):return box((x0+x1)/2,(y0+y1)/2,z0,x1-x0,y1-y0,z1-z0)
def d_bore_x(a,b):
    return xrod(a,b,3.06)-block(a-1,b+1,-59.64,-54,181,197)
def d_bore_y(a,b):
    return yrod(a,b,2.46)-block(1.86,6,a-1,b+1,183,195)


def gear(name):
    axis,count,lo,hi,center,pinion=GEARS[name]
    profile=teeth(count,pinion)
    # U=Y, V=Z for pitch. U=-X, V=Z for roll. Both right-handed.
    basis=np.array([[0.,0.,1.],[1.,0.,0.],[0.,1.,0.]]) if axis=='X' else np.array([[-1.,0.,0.],[0.,0.,1.],[0.,1.,0.]])
    offset=np.array(center)+basis[:,2]*lo
    prism=md.CrossSection([profile]).extrude(hi-lo).transform(np.column_stack((basis,offset)))
    points=np.column_stack((profile,np.zeros(len(profile))))@basis.T+offset
    body=Node('N1_profile',(points,basis[:,2]*(hi-lo)),prism)
    if not pinion:
        return body-(d_bore_x(6,11) if axis=='X' else d_bore_y(-89,-83))
    # Collar extends away from the mesh. 20T spline inserts remain trial envelopes.
    if axis=='X':
        body=body+xrod(10.57,12.8,4.65,z=209)
        # Only overlap the collar with the blank beyond the wheel's axial end.
        return body-xrod(8.1,13,3.37,z=209)-xrod(6.,9.,1.1,z=209)-xrod(6.,7.25,2.05,z=209)
    body=body+yrod(-84.04,-79.45,4.65,z=207)
    return body-yrod(-84.,-79.,3.42,z=207)-yrod(-89.,-83.,1.1,z=207)-yrod(-89.,-86.25,2.05,z=207)


class Input(Part):
    def __init__(self,name,shape,axis):
        self.axis=axis
        super().__init__(name,'joint',shape,'yaw' if axis=='X' else 'pitch')

    def posed(self,a=0,b=0,c=0,t=0):
        if self.axis=='X':
            spun=move(self.m,np.array([0.,-62.,209.]),0.,-4*b)
            return move(spun,PIVOT,a)
        spun=move(self.m,np.array([0.,-84.,207.]),0.,0.,-2*c)
        return move(spun,PIVOT,a,b)


def upgrade(parts):
    result=dict(parts)
    def put(name,shape,group,kind='frame'):
        result[name]=Part(name,kind,shape,group)
    def joint(name,shape,group):put(name,shape,group,'joint')
    for name, (axis,_,_,_,_,pinion) in GEARS.items():
        if pinion:result[name]=Input(name,gear(name),axis)
        else:joint(name,gear(name),'pitch' if axis=='X' else 'head')

    # Two through-pins and their fork seat remain compatible with the C1 dock.
    fork=box(0,-62,164,49.8,19.2,7)
    for x in interfaces.PINS:
        fork=fork-box(x,-62,163,6.6,10.6,9)-interfaces.bore(x,167.5,1.4,-73,-51)
    for side,x in [('L',-9.),('R',12.5)]:
        ear=box(x,-62,170.9,2.8,12,18.1)+xrod(x-1.4,x+1.4,6)
        fork=fork+ear-xrod(x-2,x+2,4.04)
        joint('Pitch_bush_'+side,xrod(x-1.35,x+1.35,4)-xrod(x-2,x+2,3.08),'yaw')
    # Pitch motor. Shift 1.7 mm to reserve the retaining lip and keep clear of both outer skins.
    motor=eco.servo((8.1,-62,209),(-1,0,0),(0,0,1))-xrod(8.,12.35,.95,z=209)
    result['Pitch_retainer']=Input('Pitch_retainer',xrod(6.45,7.25,1.75,z=209)+xrod(7.,11.8,.9,z=209),'X')
    fork=fork+block(17.5,24.,-55.5,-48.5,167.,232.15)
    for idx,z in enumerate((199.7,229.1),1):
        land=block(19.6,24.6,-67.9,-51.,z-2.85,z+2.85)
        drill=xrod(16.,28.,1.16,z=z)
        fork=fork+land-drill
        motor=motor-drill
        bolt=xrod(15.25,24.8,1.,z=z)+xrod(24.6,26.5,1.9,z=z)
        nut=box(16.20,-62,z-2.,1.8,4.,4.)-xrod(14.,18.,1.05,z=z)
        joint('Pitch_tab_bolt_'+str(idx),bolt,'yaw')
        joint('Pitch_tab_nut_'+str(idx),nut,'yaw')
    put('MG92B_pitch',motor,'yaw','drive')
    put('H1_PWM_fork',fork,'yaw')

    # Shoulder against the left bush, removable clip on the right.
    shaft=xrod(-12.,-10.6,4.25)+xrod(-10.8,15.95,3)
    shaft=shaft-block(-7.25,17.,-59.7,-54,182,196)
    shaft=shaft-(xrod(14.12,15.25,4)-xrod(14.,15.4,2.68))
    clip=xrod(14.2,15.15,4.1)-xrod(14.,15.3,2.73)-block(14.,15.3,-62.,-55.,187.2,190.8)
    joint('Trunnion',shaft,'pitch')
    joint('Pitch_clip',clip,'pitch')
    for n,a,b in [('L',-7.45,-6.15),('M',6.1,6.5),('R',10.4,10.98)]:
        joint('Pitch_thrust_'+n,xrod(a,b,4.15)-xrod(a-.1,b+.1,3.13),'pitch')

    # Roll carrier. A longitudinal bearing sleeve reacts the cantilever load.
    yoke=block(-6,6,-68.,-58.,184.,200.7)-d_bore_x(-7,7)
    yoke=yoke+block(-5.9,5.9,-77.,-65.,192.24,194.1)+yrod(-83.25,-70.,4.5)
    yoke=yoke-yrod(-84.,-69.8,3.54)
    motor=eco.servo((0,-84,207),(0,-1,0),(0,0,1))-yrod(-84.5,-79.5,.95,z=207)
    result['Roll_retainer']=Input('Roll_retainer',yrod(-87.7,-86.25,1.75,z=207)+yrod(-86.4,-80.,.9,z=207),'Y')
    # One-side bridge avoids the pitch train. Tab-hole stations require a real sample.
    yoke=yoke+block(-9.4,-6.35,-72.45,-68.,198.,230.0)
    for idx,z in enumerate((197.7,227.1),1):
        land=block(-9.4,5.8,-72.5,-67.5,z-2.85,z+2.85)
        yoke=yoke+land-yrod(-76,-66.95,1.05,z=z)
        motor=motor-yrod(-76,-70.,1.16,z=z)
        bolt=yrod(-75.2,-67.75,1.,z=z)+yrod(-76.85,-75.,1.9,z=z)
        joint('Roll_tab_bolt_'+str(idx),bolt,'pitch')
    put('MG92B_roll',motor,'pitch','drive')
    put('Roll_platform',yoke,'pitch')
    joint('Roll_bush',yrod(-83.2,-70.05,3.5)-yrod(-84.,-69.,2.48),'pitch')
    roll=yrod(-97.55,-96.2,3.5)+yrod(-96.4,-68.42,2.4)
    roll=roll-block(1.8,6.,-96.2,-68.,183.,195.)
    roll=roll-(yrod(-69.86,-68.84,3)-yrod(-70.,-68.6,2.05))
    clip=yrod(-69.75,-68.96,3.)-yrod(-70.,-68.6,2.11)-block(0.,4.,-70.,-68.5,187.5,190.5)
    joint('Roll_output_E1',roll,'head')
    joint('Roll_clip',clip,'head')
    joint('Roll_thrust',yrod(-91.85,-88.15,3.45)-yrod(-92.,-88.,2.52),'head')
    put('Head_carrier',parts['Head_carrier'].shape-d_bore_y(-97.,-91.),'head')
    return result


def build(part):
    """The shared STEP writer can call this function on every part."""
    import export
    if part.name not in GEARS:return export.build(part)
    return build_gear(part)


def build_gear(part):
    """One spline per involute flank, true circular root/tip arcs and cylindrical cuts."""
    import export as ex
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.collections import HArray1_gp_Pnt as TColgp_HArray1OfPnt
    from OCP.gp import gp_Pnt, gp_Vec
    def prism(pts,axis):
        ww=BRepBuilderAPI_MakeWire()
        count=GEARS[part.name][1]
        period=len(pts)//count
        n=(period-4)//2
        assert n in (9,10)
        pts=[gp_Pnt(*p) for p in pts]
        def add(*args):ww.Add(BRepBuilderAPI_MakeEdge(*args).Edge())
        def involute_edge(points):
            seq=TColgp_HArray1OfPnt(1,len(points))
            for j,pt in enumerate(points,1):seq.SetValue(j,pt)
            it=GeomAPI_Interpolate(seq,False,1.e-8)
            it.Perform()
            assert it.IsDone()
            add(it.Curve())
        for k in range(count):
            p=pts[k*period:(k+1)*period]
            if n==10:add(p[0],p[1])
            involute_edge(p[n-9:n])
            add(GC_MakeArcOfCircle(p[n-1],p[n],p[n+2]).Value())
            involute_edge(p[n+2:n+11])
            if n==10:add(p[2*n],p[2*n+1])
            add(GC_MakeArcOfCircle(p[2*n+1],p[2*n+2],pts[(k+1)*period%len(pts)]).Value())
        assert ww.IsDone()
        face=BRepBuilderAPI_MakeFace(ww.Wire()).Face()
        return BRepPrimAPI_MakePrism(face,gp_Vec(*axis)).Shape()
    def cad(node):
        if node.k=='N1_profile':return prism(*node.args)
        if node.k in ('union','cut'):
            op=ex.BRepAlgoAPI_Fuse if node.k=='union' else ex.BRepAlgoAPI_Cut
            return op(*[cad(k) for k in node.args]).Shape()
        return ex.cad(node)
    sol=cad(part.shape)
    solids=list(ex.shapes(sol,ex.TopAbs_SOLID))
    assert len(solids)==1 and ex.BRepCheck_Analyzer(solids[0]).IsValid(),part.name
    assert abs(ex.volume(solids[0])/part.m.volume()-1)<.012,part.name
    return solids[0]
