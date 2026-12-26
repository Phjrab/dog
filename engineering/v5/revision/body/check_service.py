"""Independent continuous linear service sweeps and static interface checks.
All positive runs reject any intersection larger than 1e-4 mm³.
"""
import csv
import sys
import trimesh
from upgrade import HERE, V5, BOARD, CRADLE, DOCK, SHOE_X, clip_centers, sidebox, upgrade
from frame import box, drill, solid
from module_checks import shell_parts
import eco
sys.path.insert(0,str(V5/'layout'))
from check_bp import pair, span, MODES

def write(name,headers,rows):
    with (HERE/name).open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(headers)
        writer.writerows(rows)

def clip_sweep(side,y):
    # Each prism sweeps upward 12 mm, then toward the open back.
    # Filling holes conservatively includes material at the removed screw.
    blocks=[(43.,62.8,y-3.25,y+3.25,60.4,63.4),(43.,51.1,59.,66.,60.4,63.4),
            (43.,51.1,63.45,66.,55.2,62.),(60.8,62.8,y-3.,y+3.,58.,61.)]
    result=None
    for a,b,c,d,e,f in blocks:
        v=sidebox(side,a,b,c,d,e,f+12.)+sidebox(side,a,b,c,d+180.,e+12.,f+12.)
        result=v if result is None else result+v
    return result.m

def board_sweep(board):
    # Exact union of translated front relief and base block. Omitting the rear
    # cutout overestimates material only at the open end of the sweep.
    moving=span(board,180.)
    for side in (-1,1):
        moving=moving-sidebox(side,49.,53.,-29.,-13.,60.05,91.).m
    return moving

def run():
    old=eco.merged('BP')
    revised=upgrade(old)
    ps={n:p.m for n,p in revised.items()}
    static=[]
    front={}
    for mode in MODES:
        shell=shell_parts('B',mode)
        for k in ('body','left','right','intake'):
            shell['vent-'+k]=solid(trimesh.load_mesh(V5/'thermal'/'assembled'/f'{mode}-{k}.stl'))
        for n,p in revised.items():
            if old.get(n) is not p and n!=BOARD:
                for k,m in shell.items():
                    static.append([mode,n,k,*pair(ps[n],m)])
        # Keep the forward panel variant (plain or vented) and head assembly.
        for k in ('body','vent-body','head','pads','head-mount'):
            m=shell[k]
            if k.endswith('body'):
                m=m.trim_by_plane((0.,-1.,0.),.5)
            front[mode+'-'+k]=m
    write('shell-fit.csv',['shell','part','against','gap_cap10_mm','overlap_mm3'],static)
    print('shell',len(static),'min',min(static,key=lambda r:r[-2]))
    service=[]
    def check(label,moving,exclude):
        for name,obstacle in {**ps,**front}.items():
            if name not in exclude:
                service.append([label,name,*pair(moving,obstacle)])
    check('pack+180',span(ps['RRC2054'],180.),{'RRC2054'})
    removed=set(eco.modules_for('BP')['T1'])|{'DC_elbow'}
    for i,x in enumerate(SHOE_X,1):
        name='C1_shoe_bolt_'+str(i)
        # A conservative driver shaft plus the entire upward travel of the head.
        m=drill(x,68,49.5,1.25,90.5)+drill(x,68,54.5,2.3,85.5)
        check('extract-'+name,m.m,removed|{name})
        removed.add(name)
    removed.update({n for n in ps if n.startswith(('C1_tail_dock_','C1_tail_insert_'))})
    for side,area,key,x,y in clip_centers():
        if area!='Rear':
            continue
        bolt,clip='R1_guard_bolt_'+key,'R1_guard_clip_'+key
        m=drill(x,y,49.4,1.5,90.6)+drill(x,y,63.4,3.,76.6)
        check('extract-'+bolt,m.m,removed|{bolt})
        removed.add(bolt)
        check('extract-'+clip,clip_sweep(side,y),removed|{clip})
        removed.add(clip)
    moving=board_sweep(ps[BOARD])
    for dx in (0.,-.25,.25):
        check(f'board+180_dx{dx:+.2f}',moving.translate((dx,0,0)),removed|{BOARD})
    results=[]
    for tag,group,path in [('base',old,span(old[BOARD].m,180.)),('R1',revised,moving)]:
        for i in (1,2):
            name='C1_shoe_insert_'+str(i)
            results.append([tag,'board_sweep',name,*pair(group[name].m,path)])
        seat=group[CRADLE].m^box(0,68.,48.,40.,9.5,7.).m
        results.append([tag,'board_sweep','deck_Y63.25_to_72.75',*pair(seat,path)])
    negative=[]
    for _,area,key,_,_ in clip_centers():
        name='R1_guard_clip_'+key
        results.append(['R1','board_static',name,*pair(ps[BOARD],ps[name])])
        if area=='Rear':
            negative.append(['R1','board+2',name,*pair(ps[BOARD].translate((0,2.,0)),ps[name])])
    for key in ('L','R'):
        rail=ps[CRADLE]^sidebox(-1 if key=='L' else 1,51.9,61.,-20.,61.,53.6,64.).m
        for dx in (0.,-.25,.25):
            results.append(['R1',f'board_sweep_dx{dx:+.2f}','rail_'+key,*pair(rail,moving.translate((dx,0,0)))])
    headers=['revision','test','against','gap_cap10_mm','overlap_mm3']
    write('service.csv',headers[1:],service)
    write('retention.csv',headers,results)
    write('negative-control.csv',headers,negative)
    print('results',results,'control',negative,'service',len(service))
    problems=[r for r in service+static+results if r[-1]>.0001]+[r for r in negative if r[-1]<=.0001]
    if problems:
        raise ValueError(problems)
if __name__=='__main__':
    run()
