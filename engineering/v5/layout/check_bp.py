"""Neutral and service-volume checks on the B-prime candidate and comparison cases."""
from __future__ import annotations
import csv
import sys
from pathlib import Path
from itertools import product, combinations
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'design'))
from bprime import modules_for, merged, BAT_Y, BATT_D, BATT_W
from interfaces import modules_for as base
from module_checks import shell_parts
from frame import box, block

CAP=10.
MODES=('print','felt')
SEAM=-.5


def write(name,columns,rows):
    with (HERE/name).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(columns)
        w.writerows(rows)


def pair(m,n):
    a,b=m.bounding_box(),n.bounding_box()
    lower=max(max(a[k]-b[k+3],b[k]-a[k+3]) for k in range(3))
    if lower>=CAP:
        return CAP,0.
    gap=m.min_gap(n,CAP)
    overlap=abs((m^n).volume()) if lower<=0. else 0.
    return round(gap,6),round(overlap,7)


def span(s,travel):
    x,y,z,X,Y,Z=s.bounding_box()
    return box((x+X)/2,(y+Y+travel)/2,z,X-x,Y-y+travel,Z-z).m


def hypotheses(skins):
    baseline=base('B')['C1']
    cradle=baseline['Orin_cradle_M1'].m
    choices=[('direct',19.5,23.,cradle),('pack_only_raised',25.,23.,cradle),
             ('THIN16',25.,16.,cradle),('BP',25.,23.,merged()['Orin_cradle_M1'].m)]
    cases=[]
    for label,z,h,fixed in choices:
        pack=box(0,BAT_Y,z,BATT_W,BATT_D,h).m
        for item,m in [('cradle',fixed)]+[(k,s['body']) for k,s in skins.items()]:
            gap,vol=pair(pack,m)
            cases.append((label,z,h,item,gap,vol))
            if label in ('THIN16','BP') and vol>.0001:
                raise ValueError(cases[-1])
    write('alternatives.csv',['layout','pack_bottom_z_mm','pack_height_mm','obstacle','gap_cap10_mm','overlap_mm3'],cases)
    # A single obstructed XY witness gives a necessary lower bound for Z.
    # The tray tail plate gives the independent upper bound at X=0, Y=68.
    witness=[]
    ceiling=cradle.ray_cast((0,68,0),(0,68,70))[0].position[2]
    for k,s in skins.items():
        point=(38.75,-3.5)
        floor=s['body'].ray_cast((*point,55),(*point,-5))[0].position[2]
        witness.append((k,*point,round(floor,5),0.,68.,ceiling,ceiling-23.,round(floor+23.-ceiling,5)))
        if floor+23.<=ceiling:
            raise ValueError('No exclusion witness')
    write('height-witness.csv',['cover','floor_x','floor_y','floor_z','shelf_x','shelf_y','shelf_bottom_z',
                                'pack_base_upper_bound_z','vertical_deficit_mm'],witness)
    print('pack tests',cases,'witness',witness,flush=True)


def run():
    skins={k:shell_parts('B',k) for k in MODES}
    hypotheses(skins)
    original=base('B')
    eq=[]
    static=[]
    service=[]
    fan=[]
    attach=[]
    ceilings=[]
    blocked=[]
    for v in ('BP','THIN16'):
        groups=modules_for(v)
        ps={k:p for items in groups.values() for k,p in items.items()}
        for mod in ('H1','T1','C1'):
            names=original[mod] if mod!='C1' else ['Central_spine','C1_yaw_dock','C1_tail_insert_1','C1_tail_insert_2',
                                                'C1_tail_insert_3','C1_tail_insert_4']
            if mod!='C1' and set(original[mod])!=set(groups[mod]):
                raise ValueError('Module count')
            for name in names:
                old=original[mod][name].m
                fresh=groups[mod][name].m
                diff=abs((old-fresh).volume())+abs((fresh-old).volume())
                if diff>.0001:
                    raise ValueError(name)
                eq.append((v,mod,name,round(diff,7)))
        for n,p in ps.items():
            for mode,s in skins.items():
                for k,m in s.items():
                    static.append((v,n,mode,k,*pair(p.m,m)))
        # Registration against original B pads and oriented bearing surfaces.
        for n,p in groups['C1'].items():
            if 'spacer' not in n and 'shim' not in n and 'riser' not in n and 'power_rail' not in n:
                continue
            touching=[k for k,q in groups['C1'].items() if n!=k and pair(p.m,q.m)[0]==0.]
            if not touching:
                raise ValueError(('Floating structure',n))
            attach.append([v,n,'|'.join(touching)])
        board=ps['Orin_Nano_P3766'].m
        ztop=round(board.bounding_box()[5],6)
        # A projecting free area above the board. Check remaining mechanisms
        # throughout the height of the robot, down to the first roof contact
        # for the curved shells. No outside airflow is inferred.
        keep=box(0,34,ztop,100,54,320.-ztop).m
        for name,p in ps.items():
            if name!='Orin_Nano_P3766':
                fan.append((v,name,ztop,*pair(keep,p.m)))
        for mode,parts in skins.items():
            ceiling=(keep^parts['body']).bounding_box()[2]
            clear=box(0,34,ztop,100,54,ceiling-ztop-.1).m
            ceilings.append([v,mode,ztop,round(ceiling,6),round(ceiling-ztop,6)])
            for name,m in parts.items():
                fan.append((v,mode+'-'+name,ztop,*pair(clear,m)))
        pack='RRC2054' if v=='BP' else 'Envelope_16mm'
        omit=set(groups['T1'])|{'DC_elbow','C1_shoe_bolt_1','C1_shoe_bolt_2'}
        omit|={k for k in ps if k.startswith(('C1_tail_insert_','C1_tail_dock_'))}
        for label,part,remove in [('pack',pack,set()),('jetson','Orin_Nano_P3766',omit)]:
            moving=span(ps[part].m,180.)
            obstacles={n:p.m for n,p in ps.items() if n!=part and n not in remove}
            for n,m in obstacles.items():
                service.append((v,label,n,*pair(moving,m)))
            for mode,parts in skins.items():
                for k,m in parts.items():
                    if k in ('tail','tail-mount'):
                        if label=='pack':
                            blocked.append((v,label,mode+'-'+k,*pair(moving,m)))
                        continue
                    if k=='body':
                        m=m.trim_by_plane((0.,-1.,0.),-SEAM)
                    service.append((v,label,mode+'-'+k,*pair(moving,m)))
        print('Done',v,flush=True)
    write('interfaces.csv',['layout','module','item','symmetric_difference_from_B_mm3'],eq)
    write('attachments.csv',['layout','member','contacting_parts'],attach)
    write('skin-intersections.csv',['layout','part','cover','skin_or_adapter','gap_cap10_mm','overlap_mm3'],static)
    write('roof.csv',['layout','mode','board_top_z','first_inner_face_z','free_height_mm'],ceilings)
    write('service-negative-control.csv',['layout','withdrawal','obstacle_while_tail_on','gap_cap10_mm','overlap_mm3'],blocked)
    write('service.csv',['layout','withdrawal','obstacle','gap_cap10_mm','overlap_mm3'],service)
    write('fan.csv',['layout','obstacle','board_top_z','gap_cap10_mm','overlap_mm3'],fan)
    for k,rows in [('static',static),('service',service),('fan',fan)]:
        fail=[r for r in rows if r[-1]>.0001]
        print(k,'rows',len(rows),'closest',min(rows,key=lambda r:r[-2]),'overlaps',fail[:10])
        if fail:
            raise ValueError(k)

if __name__=='__main__':
    run()
