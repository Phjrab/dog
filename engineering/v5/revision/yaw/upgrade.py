"""Y1. Keep the original MG92B, H1 dock and pins. Change only the fixed mount."""
from pathlib import Path
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
V5=HERE.parents[1]
sys.path.insert(0,str(V5/'design'))
from frame import box, plate, drill, Part

TABS=(('F',-71.30,-1),('B',-41.90,1))
SIDES=(('L',-1),('R',1))
TAB_X=9.25
POST_X=21.
POST_Y=-49.
DRIVE='MG92B_yaw'
SADDLE='Yaw_saddle'
SPINE='Central_spine'

def jaw(s):
    # Leave a 3 mm central slot open at each tab. Side arms clear the body.
    arm=box(s*9.075,-56.6,150.,5.45,35.4,2.3)
    for _,y,_ in TABS:
        arm=arm+box(s*6.65,y,150.,10.3,5.9,2.3)
        arm=arm-drill(s*TAB_X,y,149.,1.15,5.)
    return arm

def saddle():
    # The top aperture is open for a vertical insertion before the race is fitted.
    seat=plate(0,-55.55,152.5,51.,44.1,3.5,6.)-box(0,-56.6,152.,24.7,37.0,5.)
    for _,s in SIDES:
        seat=seat+box(s*14.075,-56.6,141.,3.45,35.4,13.)
        seat=seat+box(s*11.075,-56.6,141.,9.45,35.4,6.5)
        for _,y,entry in TABS:
            seat=seat+box(s*8.65,y,141.,14.3,6.,6.5)
            # A hard stop alongside the tab limits nominal take-up to 0.10.
            seat=seat+box(s*TAB_X,y,147.,4.7,5.4,2.9)
            seat=seat-drill(s*TAB_X,y,140.,1.15,11.)
            # 4 mm square nut loaded from the nearest end. The bottom is closed.
            seat=seat-box(s*TAB_X,y+entry*1.35,142.4,4.3,7.,1.8)
        seat=seat-drill(s*POST_X,POST_Y,151.,1.4,7.)-drill(s*POST_X,POST_Y,153.8,2.7,4.)
    return seat

def reinforce(spine):
    # Remove the old hard contact between the servo base and the spine. Add
    # a local exit notch. No coordinates at any module interface are changed.
    spine=spine-box(0,-49,127.3,14.,14.,2.)-box(0,-46.,124.5,6.5,9.,5.)
    for _,s in SIDES:
        x=s*POST_X
        spine=spine+box(x,POST_Y,142.5,8.2,11.,10.)
        spine=spine-drill(x,POST_Y,144.6,1.4,10.)-box(x,-46.5,146.2,5.3,10.3,2.2)
    return spine

def upgrade(parts):
    if 'Y1_tab_bolt_LF' in parts:
        raise ValueError('Already fitted with Y1')
    if not np.allclose(parts[DRIVE].m.bounding_box(),[-6.,-74.6,128.,6.,-38.6,159.],atol=.0001):
        raise ValueError('The C1 servo datums are for E1 only')
    if not np.allclose(parts[SPINE].m.bounding_box(),[-23.5,-55.,35.,23.5,-16.,152.5],atol=.0001):
        raise ValueError('Check the B-prime spine before conversion')
    out=dict(parts)
    def put(name,shape,kind='joint'):
        out[name]=Part(name,kind,shape,'fixed')
    put(SADDLE,saddle(),'frame')
    put(SPINE,reinforce(parts[SPINE].shape),'frame')
    for suffix,s in SIDES:
        put('Yaw_block_'+suffix,jaw(s),'frame')
        x=s*TAB_X
        for end,y,_ in TABS:
            put('Y1_tab_bolt_'+suffix+end,drill(x,y,142.3,1.,10.2)+drill(x,y,152.3,1.9,2.0))
            put('Y1_tab_nut_'+suffix+end,box(x,y,142.6,4.,4.,1.6)-drill(x,y,142.,1.05,3.))
        x=s*POST_X
        put('Y1_post_bolt_'+suffix,drill(x,POST_Y,145.8,1.25,8.2)+drill(x,POST_Y,153.8,2.4,1.6))
        put('Y1_post_nut_'+suffix,box(x,POST_Y,146.4,5.,5.,2.)-drill(x,POST_Y,146.,1.30,3.))
    return out
