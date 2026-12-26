"""T1-R. Parallel cranks with 6 mm throw, fixed bridge and a transverse locking pilot."""
from pathlib import Path
import math
import sys

import numpy as np

V5 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V5/'design'))
from frame import Part, box, drill, pipe, move

INPUT = np.array([42.,76.,58.])
OUTPUT = np.array([52.,124.,58.])
THROW = 6.


def translation(t):
    rad = math.radians(t)
    return np.array([THROW*(1.-math.cos(rad)), -THROW*math.sin(rad), 0.])


class Link(Part):
    def posed(self, a=0,b=0,c=0,t=0):
        if self.group == 'tail_link':
            return self.m.translate(translation(t))
        return move(self.m,INPUT,t)


def upgrade(parts):
    out=dict(parts)
    out.pop('Tail_link_path')
    out.pop('T1_PWM_seat')
    def add(name,shape,group='fixed',kind='joint'):
        cls = Link if group in ('tail_link','tail_input') else Part
        out[name]=cls(name,kind,shape,group)
    def pin(x,y):
        return drill(x,y,51.45,1.,6.35)+drill(x,y,50.7,1.78,.9)
    def arm(x,y):
        return (drill(x,y,54.8,3.8,3.2)+box(x-3.,y,54.8,6,4.2,3.2)
                +drill(x-THROW,y,54.8,2.38,3.2))-drill(x-THROW,y,54.,1.01,5)
    motor=out['MG92B_tail'].shape-drill(42,76,57,1.01,5)
    support=out['T1_flange'].shape
    support=support+box(34.1,84.9,64.,41.2,4.2,10.4)
    for i,x in enumerate((21.90,51.30),1):
        bore=drill(x,76.,65,1.16,12)
        support=(support+box(x,78.35,69.5,5.9,16.7,4.9))-bore
        motor=motor-bore
        add('T1_tab_bolt_'+str(i),drill(x,76,65.2,1.,9.5)+drill(x,76,74.4,1.9,1.9))
        add('T1_tab_nut_'+str(i),box(x,76,65.2,4.,4.,1.8)-drill(x,76,64.,1.04,4.))
    support=support+box(44.,86.,58.4,8.,5.5,7.)
    for dx in (-1.3,1.3):
        support=support+pipe((44.+dx,86.,60.05),(52.+dx,124.,60.05),1.65)
    support=(support+drill(52,124,58.35,5.,3.35))-drill(52,124,57.,3.82,6.)
    add('T1_flange',support,kind='frame')
    add('T1_sleeve',drill(52,124,58.38,3.8,3.3)-drill(52,124,58.,3.12,5))
    add('MG92B_tail',motor,kind='drive')
    # Purchased 20T horn insert is an envelope. Fastener engagement is a pilot.
    crank=(arm(42,76)+drill(42,76,57.6,4.65,5.05))-drill(42,76,58.,3.38,6.)
    crank=crank-drill(42,76,54.,1.12,5.)-drill(42,76,54.,2.,2.1)
    add('T1_crank',crank,'tail_input')
    add('T1_hub_screw',drill(42,76,55.,1.86,1.1)+drill(42,76,55.7,1.,5.5),'tail_input')
    add('T1_drive_pin',pin(36,76),'tail_input')
    add('T1_follower_pin',pin(46,124),'tail')
    rod=pipe((36,76,53.2),(46,124,53.2),1.27)
    for x,y in [(36.,76.),(46.,124.)]:
        rod=(rod+drill(x,y,51.9,2.27,2.6))-drill(x,y,51.,1.15,5.)
    add('T1_rod',rod,'tail_link')
    spindle=arm(52,124)+drill(52,124,57.,3.,15.)
    spindle=spindle-(drill(52,124,61.8,4.,1.)-drill(52,124,61.,2.56,3.))
    # Through pilot meets the existing socket aperture at Z67.5.
    spindle=spindle-pipe((52,119,67.5),(52,129,67.5),1.03)
    add('Tail_spindle',spindle,'tail')
    clip=drill(52,124,61.92,4.05,.75)-drill(52,124,61.,2.65,3.)
    add('T1_clip',clip-box(52,121.5,61.,3.65,5.,3.),'tail')
    return out
