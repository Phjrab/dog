"""M1 removable H1/C1/T1 dog cassettes. Dimensions in mm, world frame of the V5 design.
Preserve the A/B study and build the modular revision separately.
"""
from frame import *
from collections import OrderedDict
MDIR=ROOT/'modules'
H_PORT=np.array([0.,-62.,164.])
T_PORT=np.array([2.,68.,68.])
# Coordinates along the T1 panel in world X, Z. Offset top right bore indexes orientation.
BOLTS=[(-4.5,66.),(8.5,66.),(-4.5,76.5),(8.5,75.5)]
SHOE_X=[-18.,14.0]
PINS=[-13.,13.]
def bore(x,z,r,y0,y1):return pipe((x,y0,z),(x,y1,z),r)
def modules_for(v):
    if v not in ('A','B'):raise ValueError(v)
    ps=assembly(v)
    def get(k):return ps.pop(k)
    h={k:get(k) for k in ('2XC430_PitchRoll','Roll_Upper_pitch_disk','Roll_Lower_pitch_disk','Roll_output','Head_carrier','Eye_camera')}
    t={k:get(k) for k in ('XL330_Tail','Tail_link_path','Tail_spindle')}
    # The original horn disk stays on the dog. Two keyed bosses locate the removable fork.
    fork=get('Pitch_fork').shape
    disk=drill(0,-62,159,20,5)
    for x,y in [(6,0),(-6,0),(0,-6),(0,6)]:
        disk=disk-drill(x,y-62,158,1.1,8)-drill(x,y-62,162,2.14,4)
    # Keep the original ears and full mounting-hole pattern above the new joint.
    fork=fork-box(0,-62,158,60,60,6.1)
    fork=fork+box(0,-62,164,49.8,19.2,7)
    def add(d,n,b,g='fixed',kind='frame'):d[n]=Part(n,kind,b,g)
    for i,x in enumerate(PINS):
        disk=disk+box(x,-62,163,6,10,7.5)
        disk=disk-bore(x,167.5,1.4,-73,-51)
        fork=fork-box(x,-62,163,6.6,10.6,9)-bore(x,167.5,1.4,-73,-51)
        # Pull pins, friction/retainer concept only. Reserve 1.5 mm axial head and rear extension.
        pin=bore(x,167.5,1.25,-72,-51.2)+bore(x,167.5,2.45,-73.3,-71.6)
        add(h,'H1_release_'+str(i+1),pin,'yaw','joint')
    add(h,'H1_fork',fork,'yaw')
    add(ps,'C1_yaw_dock',disk,'yaw')
    # Common tail flange, a removable variant-specific riser bolts to the Jetson cradle.
    get('Tail_cleat')
    z=59. if v=='A' else 46.5
    rear=58 if v=='A' else 60
    shelf=get('Orin_cradle').shape+box(1,(rear-3+73)/2,z-3,48,73-rear+3,3)
    shelf=shelf+box(1,67,z-4,48,12,4)
    shoe=box(-2.5,68,z,39,9,2.5)+box(2,66,z+1,22,4,81-z-1)
    flange=box(2.25,69.75,62,22.5,3.5,19)+box(15.5,76,63,4,20,16)
    for i,x in enumerate(SHOE_X):
        shelf=shelf-drill(x,68,z-5,1.85,7)
        shoe=shoe-drill(x,68,z-1,1.4,6)-drill(x,68,z+1,2.5,90-z)
        bolt=drill(x,68,z-3.5,1.25,4.8)+drill(x,68,z+1,2.3,1.4)
        add(ps,'C1_shoe_bolt_'+str(i+1),bolt,'fixed','joint')
        add(ps,'C1_shoe_insert_'+str(i+1),ring(x,68,z-3.8,1.8,1.30,3.6),'fixed','joint')
    add(ps,'Orin_cradle_M1',shelf)
    for i,(x,zz) in enumerate(BOLTS):
        shoe=shoe-bore(x,zz,1.90,63,69)
        flange=flange-bore(x,zz,1.45,67,73)
        bolt=bore(x,zz,1.25,64.5,72)+bore(x,zz,2.45,71.5,73.8)
        add(t,'T1_bolt_'+str(i+1),bolt,'fixed','joint')
        sleeve=bore(x,zz,1.85,64.1,67.9)-bore(x,zz,1.30,63,69)
        add(ps,'C1_tail_insert_'+str(i+1),sleeve,'fixed','joint')
    add(ps,'C1_tail_dock_'+v,shoe)
    add(t,'T1_flange',flange)
    return {'H1':h,'C1':ps,'T1':t}

def merged(v):return {k:p for parts in modules_for(v).values() for k,p in parts.items()}
if __name__=='__main__':
    from inspect_model import quick,skins,cl
    s={m:skins(m) for m in ('print','felt')}
    for v in 'AB':
        a=merged(v)
        print(v,len(a))
        for p,q in itertools.combinations(a.values(),2):
            x=cl(p.m,q.m)
            if x>.0001:print(v,p.name,q.name,round(x,5))
        for p in a.values():
            if len(p.m.decompose())!=1:print('split',p.name)
            for mode,surfaces in s.items():
                for k,m in surfaces.items():
                    x=cl(m,p.m)
                    if x>.0001:print(v,mode,k,p.name,round(x,4))
