"""E1 low cost PWM alternative, all 4 axes TowerPro MG92B / Adafruit 2307.
All dimensions in mm. Gears are pitch surfaces. Shoulder position and tab stations are assumed.
"""
from frame import *
import interfaces
E=ROOT/'economy'
def servo(origin,axis,span):
    # Last 5 mm of the 31 mm length are reserved for the hub. Height incl. tabs is 36 mm.
    axis=np.array(axis,float); span=np.array(span,float); o=np.array(origin,float)
    def cube(depth,offset,thick,long):
        return box_at(o-axis*depth+span*offset,np.abs(axis)*thick+np.abs(span)*long+np.abs(np.cross(axis,span))*12)
    housing=cube(18,5.4,26,22.8)+cube(10.25,5.4,2.5,36)
    return housing+pipe(o-6*axis,o,3.3)
def box_at(center,size):return box(center[0],center[1],center[2]-size[2]/2,*size)
def modules_for(v):
    if v=='BP':
        import bprime
        modules=bprime.modules_for(v)
    else:modules=interfaces.modules_for(v)
    h,c,t=(modules[k] for k in ('H1','C1','T1'))
    def add(d,n,s,g='fixed',k='frame'):d[n]=Part(n,k,s,g)
    c.pop('XL330_Yaw');t.pop('XL330_Tail')
    # Reuse the same H1 receiving prongs and T1 flange, but swap the horn adapter.
    add(c,'MG92B_yaw',servo((0,-62,159),(0,0,1),(0,1,0)),k='drive')
    for i,n in [(-1,'L'),(1,'R')]:
        add(c,'Yaw_block_'+n,box(i*8.5,-55,132,5,26,15.5))
    # A solid pilot hub replaces the 4-hole pattern for the ROBOTIS horn.
    disk=c.pop('C1_yaw_dock').shape+drill(0,-62,159,9,5)
    add(c,'C1_PWM_dock',disk-drill(0,-62,158,1.1,7),'yaw')
    add(t,'MG92B_tail',servo((42,76,58),(0,0,-1),(-1,0,0)),k='drive')
    add(t,'T1_PWM_seat',box(21.35,76,69.5,7.7,12,9.5))
    # The head port, H1 release pins, head carrier, B0520 and its separate mount remain unchanged.
    for n in ['H1_fork','2XC430_PitchRoll','Roll_Upper_pitch_disk','Roll_Lower_pitch_disk','Roll_output']:h.pop(n)
    fork=box(0,-62,164,49.8,19.2,7)
    for x in interfaces.PINS:
        fork=fork-box(x,-62,163,6.6,10.6,9)-interfaces.bore(x,167.5,1.4,-73,-51)
    for x in (-9.,12.5):
        ear=box(x,-62,171,2.8,12,18)+pipe((x-1.4,-62,189),(x+1.4,-62,189),6)
        fork=fork+ear-pipe((x-2,-62,189),(x+2,-62,189),3.2)
    # Motor cradle on the back side of the yoke. Keep clear of the pitch wheel and pivot.
    fork=fork+box(20,-51,167,8,5,8)+box(20,-49.5,171,7,5,49)
    fork=fork+box(22.75,-52.5,216,12,7,5)
    add(h,'H1_PWM_fork',fork,'yaw')
    add(h,'MG92B_pitch',servo((6.4,-62,209),(-1,0,0),(0,0,1)),'yaw','drive')
    add(h,'Pitch_input',pipe((6.6,-62,209),(10.6,-62,209),4)-pipe((5,-62,209),(12,-62,209),3.3),'yaw','joint')
    add(h,'Pitch_wheel',pipe((6.6,-62,189),(10.6,-62,189),16)-pipe((5,-62,189),(12,-62,189),3),'pitch','joint')
    add(h,'Trunnion',pipe((-11,-62,189),(14.5,-62,189),3),'pitch','joint')
    add(h,'MG92B_roll',servo((0,-84,207),(0,-1,0),(0,0,1)),'pitch','drive')
    yoke=box(0,-63,185,12,10,16)+box(0,-72,184,12,11,9)
    yoke=yoke-pipe((-7,-62,189),(7,-62,189),3)
    add(h,'Roll_platform',yoke,'pitch')
    add(h,'Roll_pinion',pipe((0,-88,207),(0,-84,207),6),'pitch','joint')
    add(h,'Roll_wheel',pipe((0,-88,189),(0,-84,189),12)-pipe((0,-89,189),(0,-83,189),2.4),'head','joint')
    add(h,'Roll_output_E1',pipe((0,-92,189),(0,-77.5,189),2.4),'head','joint')
    return modules
def merged(v):return {n:p for d in modules_for(v).values() for n,p in d.items()}
if __name__=='__main__':
    from inspect_model import skins
    ps=merged('A')
    s={k:skins(k) for k in ('print','felt')}
    for p in ps.values():
        if len(p.m.decompose())>1:print('SPLIT',p.name)
    seen=set()
    for ang in [(0,0,0,0),(-30,-15,-12,-18),(30,15,12,18),(30,-15,12,18),(-30,15,-12,18)]:
        pos={p.name:p.posed(*ang) for p in ps.values()}
        for m in s:
            for k,x in s[m].items():
                pos[m+'-'+k]=move(x,PIVOT,*ang[:3]) if k=='head' else move(x,TAIL,ang[3]) if k=='tail' else x
        for n,o in itertools.combinations(pos,2):
            if (n,o) in seen or (o not in ps and n not in ps):continue
            a,b=pos[n],pos[o]
            x=(a^b).volume()
            if x>.0001:print(ang,n,o,round(x,3),flush=True);seen.add((n,o))
