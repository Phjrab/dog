"""E1-BP revision 1. Retain the OEM guard, original board datum and actuator interfaces.

Call upgrade(eco.merged('BP')). Only replacement solids and new parts are
assigned. No edits to the supplied parts or their geometry are performed.
"""
from __future__ import annotations
from pathlib import Path
from itertools import product
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
V5=HERE.parents[1]
sys.path.insert(0,str(V5/'design'))
from frame import box, drill, Part
from interfaces import SHOE_X

BOLT_X=56.25
CLIPS=(('Front',-18.),('Rear',57.75))
BOARD='Orin_Nano_P3766'
CRADLE='Orin_cradle_M1'
DOCK='C1_tail_dock_BP'
# The four small no-component regions above the guard edge are conservative.
# The board itself is never machined. Check these regions against the OEM.
EDGE_WINDOWS=(('Front',49.,-29.,-13.),('Rear',42.,54.,64.))
REV_HEAD='R1_'

def sidebox(side,lo,hi,y0,y1,z0,z1):
    return box(side*(lo+hi)/2,(y0+y1)/2,z0,hi-lo,y1-y0,z1-z0)

def clip_centers():
    for side,(area,y) in product((-1,1),CLIPS):
        yield side,area,('L' if side<0 else 'R')+'_'+area,side*BOLT_X,y

def dock_nut(x):
    # Anti-rotation square under-flange and threaded barrel, installed from below.
    return (box(x,68,49.6,6.,6.,.9)+drill(x,68,50.4,2.,1.8))-drill(x,68,49.,1.30,4.)

def side_nut(x,y):
    return box(x,y,50.7,5.5,5.5,2.4)-drill(x,y,50.,1.55,4.)

def retention(side,area,x,y):
    # The outer return prevents gross rotation if clamping friction is lost.
    if area=='Front':
        hook=sidebox(side,49.5,62.8,y-4.,y+4.,60.4,63.4)
    else:
        hook=sidebox(side,43.,62.8,y-3.25,y+3.25,60.4,63.4)
        hook=hook+sidebox(side,43.,51.1,59.,66.,60.4,63.4)
        hook=hook+sidebox(side,43.,51.1,63.45,66.,55.2,62.)
    return (hook+sidebox(side,60.8,62.8,y-3.,y+3.,58.,61.))-drill(x,y,59.,1.7,6.)

def upgrade(parts):
    out=dict(parts)
    base=out[BOARD]
    bounds=base.m.bounding_box()
    if not np.allclose(bounds,[-51.5,-27.8769,53.5,51.5,63.,88.266],atol=.0001):
        raise ValueError('Review PCB and guard datums before adapting another layout')
    if any(k.startswith(REV_HEAD) for k in out):
        raise ValueError('Pass the original E1-BP assembly only')
    def setpart(name,geometry,kind='frame'):
        out[name]=Part(name,kind,geometry)
    board=base.shape
    # The guards' original CAD bosses are blind. Do not put screws through them.
    tray=out[CRADLE].shape
    for side in (-1,1):
        for _,limit,front,rear in EDGE_WINDOWS:
            board=board-sidebox(side,limit,53.,front,rear,60.05,91.)
        for y in (-9.,49.):
            tray=tray+drill(side*46.,y,50.5,1.9,3.)
        # Front stop lands below the I/O connectors and clears the DC elbow.
        tray=tray+sidebox(side,43.,52.,-30.5,-22.,50.5,53.5)
        tray=tray+sidebox(side,43.,51.,-30.5,-28.4,52.,57.1)
    # Drop only the shelf beneath the removable receiver, leaving the battery
    # underside clearance and the existing tail flange mounting face intact.
    tray=tray-box(1.,68.6,52.5,50.,10.8,5.)
    dock=out[DOCK].shape+box(-2.5,68,52.5,39.,9.,1.6)
    for i,x in enumerate(SHOE_X,1):
        tray=tray-drill(x,68,49.,2.1,6.)-box(x,68,49.,6.3,6.3,1.5)
        dock=dock-drill(x,68,52.,1.4,3.)
        setpart('C1_shoe_insert_'+str(i),dock_nut(x),'joint')
        screw=drill(x,68,49.5,1.25,5.3)+drill(x,68,54.5,2.3,1.4)
        setpart('C1_shoe_bolt_'+str(i),screw,'joint')
    for side,area,key,x,y in clip_centers():
        # Drilled outside the guard, with recessed square hardware under the rail.
        tray=tray+sidebox(side,52.,60.5,y-4.5,y+4.5,50.5,60.4)
        tray=tray-drill(x,y,49.,1.7,13.)-box(x,y,50.,5.8,5.8,3.10)
        setpart('R1_guard_clip_'+key,retention(side,area,x,y))
        setpart('R1_guard_nut_'+key,side_nut(x,y),'joint')
        setpart('R1_guard_bolt_'+key,drill(x,y,49.4,1.5,14.4)+drill(x,y,63.4,2.75,3.),'joint')
    setpart(BOARD,board,'board')
    setpart(CRADLE,tray)
    setpart(DOCK,dock)
    return out
