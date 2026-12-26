"""V5 millimetre nominal reference assembly. B-rep primitives are also evaluated as manifold meshes.
Stationary parts, joint carriers and clearance reservations are kept as separate catalog items.
"""
from pathlib import Path
import sys, json, math, csv, itertools, numpy as np
D=Path(__file__).resolve().parent
ROOT=D.parent
sys.path.insert(0,str(ROOT/'shell'))
from geometry import M, md, block, cyl, combine, solid, to_tri, move, PIVOT, TAIL
import trimesh

# Primitive tree shared by mesh checks and the analytic STEP writer.
class Node:
    def __init__(self,k,args,mesh):
        self.k,self.args,self.m=k,args,mesh
    def __add__(self,b):return Node('union',(self,b),self.m+b.m)
    def __sub__(self,b):return Node('cut',(self,b),self.m-b.m)

def box(x,y,z,w,d,h):
    # Z is the bottom
    return Node('box',(x-w/2,y-d/2,z,w,d,h),block((x,y,z+h/2),(w,d,h)))
def pipe(a,b,r,n=48):
    a,b=np.array(a,float),np.array(b,float)
    length=np.linalg.norm(b-a)
    direction=(b-a)/length
    u=np.cross([0.,1.,0.] if abs(direction[1])<.92 else [0.,0.,1.],direction)
    u/=np.linalg.norm(u)
    matrix=np.column_stack((u,np.cross(direction,u),direction,a))
    return Node('pipe',(*a,*b,r),M.cylinder(length,r,r,n).transform(matrix))
def drill(x,y,z,r,h):return pipe((x,y,z),(x,y,z+h),r)
def plate(x,y,z,w,d,h,r):
    return Node('plate',(x,y,z,w,d,h,r),combine(*[cyl((x+i*(w/2-r),y+j*(d/2-r),z+h/2),2,r,h,40) for i,j in itertools.product([-1,1],repeat=2)]).hull())
def ring(x,y,z,ro,ri,h):return drill(x,y,z,ro,h)-drill(x,y,z-1,ri,h+2)
def holegrid(p,x,y,z,sx,sy,r,h=10):
    for i,j in itertools.product([-1,1],repeat=2):p=p-drill(x+i*sx,y+j*sy,z-1,r,h+2)
    return p
def slotted(x,y,z,w,d,h,border=6):
    return plate(x,y,z,w,d,h,4)-plate(x,y,z-1,w-border*2,d-border*2,h+2,4)
class Part:
    def __init__(self,name,kind,shape,group='fixed'):
        self.name,self.kind,self.shape,self.m,self.group=name,kind,shape,shape.m,group
        if self.m.status()!=md.Error.NoError or self.m.volume()<=0:raise ValueError(name)
    def posed(self,a=0,b=0,c=0,t=0):
        if self.group=='fixed':return self.m
        if self.group=='tail':return move(self.m,TAIL,t)
        return move(self.m,PIVOT,a,b if self.group!='yaw' else 0,c if self.group=='head' else 0)

def assembly(v):
    items={}
    def add(name,kind,shape,group='fixed'):
        if name in items:raise ValueError(name)
        items[name]=Part(name,kind,shape,group)
    low=v=='A'
    bz=59 if low else 46.5
    cy=15.5 if low else 17.5
    # Jetson's OEM -Y port bank now faces forward. Conservative enclosure of 1,393 solids incl guard.
    add('Orin_Nano_P3766','board',box(0,cy+.06155,bz,103,90.8769,34.766))
    add('DC_elbow','wiring',box(-43.46,cy-57.3769,bz+4.5,12,24,13))
    by,bz0=(36,30) if low else (18,95)
    add('RRC2054','battery',box(0,by,bz0,77.65,85.35,23))
    pmy,pmz=(-12,108) if low else (12,25.5)
    pcy,pcz=(-16,129) if low else (46,25.5)
    add('PMM20_allowance','electronics',box(0,pmy,pmz,87,22.4,16))
    add('PDB_allowance','electronics',box(0,pcy,pcz,72,36,16))
    # Neck, 2XC upright. OEM X -> X, Y -> Z, Z -> -Y. Lower axis X at P and upper axis -Y at P + 24 Z.
    # Include 0.9 mm output projection of case and both horn/idler ends from OEM STEP.
    add('2XC430_PitchRoll','drive',box(.5,-62.5,177.75,37,37,46.5)
        +pipe((-20,-62,189),(20.9,-62,189),10.25)
        +pipe((0,-82.9,213),(0,-42,213),10.25),'pitch')
    # With idler, XL330 is 29 deep. Horn is on the +Z side, output at Z=159.
    add('XL330_Yaw','drive',box(0,-54.5,133,20,34,23)+drill(0,-62,156,8,3)+drill(0,-62,130,8,3))
    add('XL330_Tail','drive',box(34.5,76,61,34,20,23)+drill(42,76,58,8,3)+drill(42,76,84,8,3))
    add('Tail_link_path','wiring',pipe((42.2,84.9,58),(52,124,58),3)+box(42,80,54,5,13,4))
    add('Tail_spindle','joint',drill(52,124,61,3,11),'tail')
    # Arducam B0520. Nominal total depth 17.3, full 19.5 height reserved.
    # The OEM drawing omits shoulder depths, exit coordinates and lens outside diameter.
    # Use a trial split, keeping the lens concentric with the Maltese eye.
    camera=box(27.6,-108.9,227.15,15,11,19.5)
    camera=camera+pipe((27.6,-120.7,239.15),(27.6,-114.2,239.15),6.4)
    camera=camera+drill(27.6,-106.,211.,2.,16.5)
    add('Eye_camera','optics',camera,'head')
    # Yaw race and independent yoke. PCD 12 horn holes. Bearing pair shown by swept volume.
    add('Yaw_race','joint',ring(0,-62,156,20,10,3.0))
    yoke=drill(0,-62,159,20,5)
    for x,y in [(6,0),(-6,0),(0,-6),(0,6)]:yoke=yoke-drill(x,y-62,158,1.1,7)
    yoke=yoke+box(0,-62,159,49.8,15,5)
    for x,y in [(6,0),(-6,0),(0,-6),(0,6)]:yoke=yoke-drill(x,y-62,158,1.1,7)
    for sign,x in [(-1,-22),(1,22.9)]:
        ear=box(x,-62,163,4,16,26)+pipe((x-2,-62,189),(x+2,-62,189),11)
        ear=ear-pipe((x-3,-62,189),(x+3,-62,189),3.2)
        for dy,dz in [(8,0),(-8,0),(0,-8),(0,8)]:
            ear=ear-pipe((x-3,-62+dy,189+dz),(x+3,-62+dy,189+dz),1.1)
        yoke=yoke+ear
    add('Pitch_fork','frame',yoke,'yaw')
    # 24 mm centre spacing 1:1 transfer. Nominal pitch circles only, not toothed gear solids.
    for z,nam in [(213,'Upper'),(189,'Lower')]:
        g=pipe((0,-88,z),(0,-83,z),12)-pipe((0,-89,z),(0,-82,z),2.5)
        for dx,dz in [(8,0),(-8,0),(0,-8),(0,8)]:
            g=g-pipe((dx,-89,z+dz),(dx,-82,z+dz),1.1)
        add('Roll_'+nam+'_pitch_disk','joint',g,'pitch')
    add('Roll_output','joint',pipe((0,-92,189),(0,-81.5,189),2.4),'head')
    add('Head_carrier','frame',box(0,-94,184,12,4,49)+box(0,-94,229,30,4,7),'head')
    # Split face plate: case mounts to inboard fixed tower, not the rotating fork.
    yawplate=plate(0,-55,152.5,51,43,3.5,6)-box(0,-54.5,151,21,35,7)
    for i in (-1,1):
        yawplate=yawplate+box(i*13,-53,131,4,29,23)
        for y in (-62,-44):
            yawplate=yawplate-pipe((i*16,y,142),(i*10,y,142),1.4)
    add('Yaw_saddle','frame',yawplate)
    # Rail cross sections differ between A (ladder) and B (rear-open tray with central spine).
    zt=bz-3.0
    tray=slotted(0,cy,zt,110,85,3,7)
    for i,j in itertools.product([-1,1],repeat=2):
        y=cy+2.5+j*29
        tray=tray+box(i*46.5,y,zt,9,9,3)
        tray=tray-drill(i*46,y,zt-1,1.4,6)
    for i in (-1,1):
        tray=tray+box(i*53.5,cy,zt+2.5,3,54,8.5)
    add('Orin_cradle','frame',tray)
    batt=slotted(0,by,bz0-3,86,89,3,6)
    for i in (-1,1):
        batt=batt+box(i*41,by,bz0-1,3,56,8)
        for y in (by-18,by+18):batt=batt-box(i*41,y,bz0-5,1.8,10,15)
    add('Pack_basket','frame',batt)
    # Anchors clear both servo and the power wiring on -X.
    if low:
        for i in (-1,1):
            r=box(i*23,-51,41,8,10,111.5)
            r=r+box(i*23,-32,41,8,42,6)+box(i*23,-14,30,8,8,26)
            r=r+box(i*23,-12,27,8,7,8)
            r=r+box(i*23,-20,53.4,8,37,2.6)
            r=r+pipe((i*23,-51,124),(i*23,-36,52),3.0)
            add(('L' if i<0 else 'R')+'_truss','frame',r)
        for i in (-1,1):
            add(('L' if i<0 else 'R')+'_rear_post','frame',box(i*41,53,37,3,12,zt-37))
    else:
        r=box(0,-49,35,24,12,91)+box(0,-49,122,47,12,6)
        for i in (-1,1):
            r=r+box(i*21,-49,126,5,11,26.5)
        r=r+box(0,-33,35,24,34,6)+box(0,-22,41,24,9,zt-41)
        r=r-box(0,-49,49,12,16,56)
        add('Central_spine','frame',r)
        for i in (-1,1):
            add(('L' if i<0 else 'R')+'_pack_riser','frame',box(i*54.5,cy,zt+11,4,46,92-zt-11)+box(i*49.75,cy,92,13.5,46,3))
    # Service electronics carrier, underside mounting pins are provisional.
    p=holegrid(slotted(0,pcy,pcz-2.5,76,40,2.5,8),0,pcy,pcz-2.5,32,14,1.4)
    add('Power_card_mount','frame',p)
    add('PMM_mount','frame',slotted(0,pmy,pmz-2.5,91,26.4,2.5,5))
    for i in (-1,1):
        if low:
            k=box(i*54,-6,zt+11,3,10,pmz-zt-11)
            k=k+box(i*49.5,-6,pmz-2.5,8,10,2.5)
            k=k+box(i*47,-6,pmz-1,3,10,pcz-pmz+1)
            k=k+box(i*42.75,-6,pcz-2.5,9.5,10,2.5)
        else:
            k=box(i*46.5,24,23,4,14,zt-23)
            k=k+box(i*41.5,29.5,23,7,5,2.5)
            k=k-box(i*44.5,21,22,2,9,5)
        add(('L' if i<0 else 'R')+'_power_rail','frame',k)
    tail=box(15.5,76,63,4,20,16)
    edge=cy+42.5
    tail=tail+box(15.5,65,zt,4,2,70-zt)+box(15.5,69,65,4,10,5)
    tail=tail+box(15.5,(edge+66)/2,zt,4,66-edge,3)
    add('Tail_cleat','frame',tail)
    return items
