"""Generate shared mechanical interfaces and breed-fitting skins, all coordinates in mm.

Run with no arguments for the two sample profiles. A custom input can replace
any of the three components with an enclosed cavity and its finished shell.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from itertools import product, combinations
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/'shell'))
from build import (body_layers,head_layers,tail_layers,body_finish,head_finish,
                   tail_finish,tail_fairing,OUT,TAIL)
from geometry import solid,to_tri,cyl,combine
from mounts import head_bridge,tail_socket,slab
from interfaces import merged,SHOE_X
from pads import LOCATIONS,interval,read_mesh,stl,sweep,contacts,FOOT,SEAT,CHEEK

# Unit normals point toward the shared mechanical interface. The opposite half
# is rebuilt per envelope. No physical fastening is implied by these cuts.
SPLITS={'head':((0,1,0),-121.), 'tail':((0,-1,0),-130.),'body':((0,0,1),28.)}
PARTS=('head','body','tail')
EPS_VOL=.002
BASE={'body':-1.6,'head':-1.2,'tail':-1.2}

def profile(source):
    config=json.loads(source.read_text())
    label=config['id']
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,39}',label):
        raise ValueError('Use a short ASCII profile id')
    if set(config['parts'])!=set(PARTS):
        raise ValueError('Every profile must specify head, body, tail')
    for k,spec in config['parts'].items():
        if set(spec)=={'x_scale'}:
            sx=float(spec['x_scale'])
            if not .85<=sx<=1.15:
                raise ValueError('Synthetic test range is 0.85 to 1.15')
        elif set(spec)=={'shell_stl','cavity_stl'}:
            for field in ('shell_stl','cavity_stl'):
                spec[field]=(source.parent/spec[field]).resolve()
        else:
            raise ValueError(f'{k}: expected x_scale or shell_stl and cavity_stl')
    return label,config['parts']

def expand(m,sx,x):
    return m.translate((-x,0.,0.)).scale((sx,1.,1.)).translate((x,0.,0.))

def surfaces(spec,base):
    refs={}
    outside={}
    cavity={}
    for k in PARTS:
        if 'x_scale' in spec[k]:
            sx=float(spec[k]['x_scale'])
            pivot=TAIL[0] if k=='tail' else 0.
            refs[k]={d:expand(s,sx,pivot) for d,s in base[k].items()}
            cavity[k]=refs[k][BASE[k]]
            if sx==1.:
                outside[k]=read_mesh(OUT/f'print-{k}.stl')
        else:
            cavity[k]=read_mesh(spec[k]['cavity_stl'])
            outside[k]=read_mesh(spec[k]['shell_stl'])
    # Re-cut world-coordinate apertures only after widening the virtual skin.
    if 'head' not in outside:
        outside['head']=head_finish(refs['head'][0]-cavity['head'])
    if 'tail' not in outside:
        outside['tail']=tail_finish(refs['tail'][0]-cavity['tail'])
    if 'body' not in outside:
        if not {'head','tail'}<=set(refs):
            raise ValueError('For an external head or tail supply a finished body or use x_scale=1.')
        outside['body']=body_finish(refs['body'][0]-cavity['body'],
                          tail_fairing(refs['tail'][2.2]), refs['head'][0])
    for k,m in outside.items():
        pieces=sorted(m.decompose(),key=lambda p:abs(p.volume()),reverse=True)
        debris=sum(abs(p.volume()) for p in pieces[1:])
        if not pieces or debris>.001 or pieces[0].volume()<=0:
            raise ValueError(f'{k}: target body fragmented')
        if debris:
            print(f'{k} numerical slivers removed: {debris:.8f} mm3',flush=True)
        outside[k]=pieces[0]
    return cavity,outside

def body_adapter(sign,location,inside,rail_z):
    # Same V5 seat and web dimensions as shell/pads.py. Keep the unabridged
    # analytic faces until after the common region is split. Generic mesh
    # simplification on the entire shoe can move vertices on the rail seat.
    area,y,depth,feet=location
    def prism(left,right,low,high):
        return slab(*interval(sign,left,right),y-depth/2,y+depth/2,low,high)
    seat_z=rail_z-SEAT
    seat=prism(49.5,58.25,seat_z-3.2,seat_z)
    guide=prism(55+CHEEK,58.25,seat_z-1.5,rail_z+4.5)
    low,low_z,cut_z=(59.4,11.5,20.5) if area=='front' else (54.,7.,15.)
    end=53.6
    spine=(prism(low-4.,low+4.,0.,low_z)+prism(end-4.,end+4.,seat_z-3.7,seat_z-2.8)).hull()
    def cap(z):
        u=(z-low_z)/(seat_z-3.7-low_z)
        x=sign*(low+(end-low)*u)
        return cyl((x,y,z),1,1.55,depth+4,28)
    slot=(cap(cut_z)+cap(seat_z-7.5)).hull()
    sole=prism(*feet,0.,rail_z-8.)-inside.translate((0,0,FOOT+3.4))
    return (combine(seat,guide,spine,sole)^inside.translate((0,0,FOOT)))-slot

def adapters(cavity,frames):
    yield 'head','head',head_bridge(cavity['head'])
    yield 'tail','tail',tail_socket(cavity['tail'])
    for variant,parts in frames.items():
        zt=parts['Orin_Nano_P3766'].m.bounding_box()[2]-3.
        for loc,side in product(LOCATIONS, ('L','R')):
            name=f'{variant}-{loc[0]}-{side}'
            yield name,'body',body_adapter(-1 if side=='L' else 1,loc,cavity['body'],zt)

def difference(m,n):
    return abs((m-n).volume())+abs((n-m).volume())

def replay(obj,where):
    where.parent.mkdir(parents=True,exist_ok=True)
    to_tri(obj).export(where)
    m=read_mesh(where)
    if abs(m.volume()-obj.volume())>.03:
        raise ValueError(f'Changed STL volume {where}')
    return m

def object_angle(name):
    return -90 if name=='head' or '-front-' in name else (0 if name=='tail' else 90)

def contact_specs(kind,name):
    # Ray direction points from outside the shell toward the mechanical core.
    if kind=='head':
        return (1,1,-180.,-118.,(-11.5,11.5),(233.,248.),.40)
    if kind=='tail':
        return (1,-1,175.,129.,(45.,59.),(70.,84.),.43)
    zone=LOCATIONS[0 if '-front-' in name else 1]
    _,y,d,(x1,x2)=zone
    return (2,1,-3.,29.,((x1,x2) if name.endswith('-R') else (-x2,-x1)),(y-d/2,y+d/2),.65)

def assess_contact(kind,name,patch,skin,profile_name,rows):
    axis,sign,start,end,first,second,expected=contact_specs(kind,name)
    grid=lambda x:np.linspace(x[0]+.15,x[1]-.15,13)
    distances=[]
    thickness=[]
    for i,j in product(grid(first),grid(second)):
        p=[i,start,j] if axis==1 else [i,j,start]
        q=p.copy()
        q[axis]=end
        wall=skin.ray_cast(p,q)
        hits=patch.ray_cast(p,q)
        if len(hits)<2 or len(wall)<2:
            raise ValueError((name,'Missing mating surface',p))
        delta=sign*(hits[0].position[axis]-wall[1].position[axis])
        wall_depth=sign*(hits[1].position[axis]-hits[0].position[axis])
        distances.append(delta)
        thickness.append(wall_depth)
        rows.append([profile_name,name,kind,'Y' if axis==1 else 'Z',
                    *[round(float(v),6) for v in (i,j,delta,wall_depth)]])
    if min(thickness)<2.4 or np.max(np.abs(np.array(distances)-expected))>.035:
        raise ValueError((name, 'Unsuitable depth or fit',min(thickness),min(distances),max(distances)))
    return len(thickness),min(thickness),np.median(thickness),min(distances),max(distances)

def write_table(path,header,rows):
    with path.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)

def validate_paths(dest):
    # No generated files are written into the baseline shell directory.
    if not dest.resolve().is_relative_to(HERE):
        raise ValueError('Use an output folder under modules/adapters')
    dest.mkdir(parents=True,exist_ok=True)

def generate(dest,configs):
    validate_paths(dest)
    frames={v:merged(v) for v in 'AB'}
    baseline={'head':head_layers(),'body':body_layers(),'tail':tail_layers()}
    inner_base={k:s[BASE[k]] for k,s in baseline.items()}
    interface={}
    base_patch={}
    interface_rows=[]
    for name,kind,obj in adapters(inner_base,frames):
        fixed,patch=obj.split_by_plane(*SPLITS[kind])
        shared_path=dest/'common'/(name+'.stl')
        replay(fixed,shared_path)
        interface[name]=fixed
        base_patch[name]=patch
        normal,offset=SPLITS[kind]
        interface_rows.append([name,kind,*normal,offset,round(fixed.volume(),5),
                               hashlib.sha256(shared_path.read_bytes()).hexdigest()])
    summary,probes,pairs,targets=[],[],[],[]
    for key,spec in configs:
        print('Generating',key,flush=True)
        out=dest/key
        out.mkdir(exist_ok=True)
        cavity,surfaces_obj=surfaces(spec,baseline)
        with zipfile.ZipFile(out/'reference-shells.zip','w',zipfile.ZIP_DEFLATED) as z:
            for kind,m in surfaces_obj.items():
                if spec[kind].get('x_scale') == 1.:
                    data=(OUT / f'print-{kind}.stl').read_bytes()
                elif 'shell_stl' in spec[kind]:
                    data=spec[kind]['shell_stl'].read_bytes()
                else:
                    data=to_tri(m.simplify(.009)).export(file_type='stl')
                t=trimesh.load_mesh(io.BytesIO(data),file_type='stl')
                if not t.is_volume or t.body_count!=1:
                    raise ValueError(f'Reimport shell {kind}')
                z.writestr(kind+'.stl',data)
                surfaces_obj[kind]=solid(t)
                targets.append([key,kind,len(t.faces),*np.round(t.extents,4),round(t.volume,4)])
        skin=surfaces_obj
        def test(name,target,left,right,category='fit'):
            gap=left.min_gap(right,6.)
            volume=abs((left^right).volume())
            pairs.append([key,name,category,target,round(gap,6),round(volume,6)])
            if volume>.00001 or gap<.05:
                raise ValueError(('Interference',pairs[-1]))
            return gap
        test('head','camera_D14',skin['head'],cyl((27.6,-128.,239.15),1,7.,54.,76),'gauge')
        test('body','power_D12',skin['body'],cyl((0.,112.,58.),1,6.,64.,64),'gauge')
        test('body','head',skin['body'],skin['head'],'neutral_shell')
        test('body','tail',skin['body'],skin['tail'],'neutral_shell')
        for kind,shell in skin.items():
            for v,items in frames.items():
                for item,q in items.items():
                    test(kind,v+'-'+item,shell,q.m,'shell_vs_frame')
        joined={}
        with zipfile.ZipFile(out/'printable.zip','w',zipfile.ZIP_DEFLATED) as z:
            for name,kind,obj in adapters(cavity,frames):
                candidate,patch=obj.split_by_plane(*SPLITS[kind])
                shared=interface[name]
                changed=difference(candidate,shared)
                if changed>EPS_VOL:
                    raise ValueError(f'{key} {name} alters shared interface by {changed} mm3')
                restored=shared+patch
                if difference(restored,obj)>EPS_VOL or len(restored.decompose())!=1:
                    raise ValueError((name,'interface is not continuous'))
                printed=replay(restored,out/'joined'/(name+'.stl'))
                joined[name]=printed
                delta=difference(patch,base_patch[name])
                patch=replay(patch,out/'custom'/(name+'.stl'))
                z.writestr(name+'.stl',stl(printed,object_angle(name)))
                contact=assess_contact(kind,name,patch,skin[kind],key,probes)
                shell_gap=test(name,kind,printed,skin[kind])
                for other,s in skin.items():
                    if other!=kind:
                        test(name,other,printed,s,'other_shell')
                minima=[]
                for v,items in frames.items():
                    if kind=='body' and not name.startswith(v+'-'):
                        continue
                    for part,obj_frame in items.items():
                        minima.append(test(name,v+'-'+part,printed,obj_frame.m,'frame'))
                    if kind=='body':
                        test(name,v+'-board+Y180',printed,sweep(items['Orin_Nano_P3766'].m),'service')
                        loc=LOCATIONS[0 if '-front-' in name else 1]
                        cradle=items['Orin_cradle_M1'].m
                        contacts(printed,skin[kind],cradle,name[-1],loc,items['Orin_Nano_P3766'].m.bounding_box()[2]-3.)
                metrics=[*contact,shell_gap,min(minima),changed,delta,printed.volume()]
                summary.append([key,name,kind,int(metrics[0]),*[round(float(v),6) for v in metrics[1:]]])
                print(' ',name,'minimum depth / shell gap',round(contact[1],3),round(shell_gap,3),flush=True)
        for a,b in combinations(joined,2):
            if '-' in a and '-' in b and a[0]!=b[0]: continue
            test(a,b,joined[a],joined[b],'adapter_pair')
    write_table(dest/'common.csv',['adapter','module','normal_x','normal_y','normal_z','offset_mm','shared_volume_mm3','sha256'],interface_rows)
    write_table(dest/'targets.csv',['profile','module','triangles','width_x_mm','depth_y_mm','height_z_mm','volume_mm3'],targets)
    write_table(dest/'fit.csv',['profile','adapter','module','rays','pad_depth_min_mm','pad_depth_median_mm','axial_gap_min_mm',
                                'axial_gap_max_mm','skin_gap_min_mm','mechanism_gap_min_mm','shared_change_mm3',
                                'custom_change_mm3','joined_volume_mm3'],summary)
    write_table(dest/'samples.csv',['profile','adapter','module','direction','x_mm','z_or_y_mm','axial_gap_mm','pad_depth_mm'],probes)
    write_table(dest/'checks.csv',['profile','adapter','check','target','gap_capped_at_6_mm','intersection_mm3'],pairs)
    hashes={source.name:hashlib.sha256(source.read_bytes()).hexdigest()
            for source in [ROOT/'design'/'interfaces.py',ROOT/'design'/'frame.py',HERE/'regenerate.py',
                           ROOT/'shell'/'mounts.py',ROOT/'shell'/'pads.py']}
    manifest={'profiles':[key for key,_ in configs],'c1_shoe_bolt_x_mm':SHOE_X,
              'source_sha256':hashes,'adapter_count':len(summary),'rays':len(probes),'pair_checks':len(pairs)}
    (dest/'run.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Adapters',len(summary),'rays',len(probes),'pairs',len(pairs))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('profiles',nargs='*',type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    defaults=[HERE/'maltese.json',HERE/'wide-x104.json']
    configs=[profile(path) for path in args.profiles or defaults]
    if len({p[0] for p in configs})!=len(configs):
        raise ValueError('Duplicate profile id')
    generate(args.out or HERE/('trial' if args.profiles else 'results'),configs)

if __name__=='__main__':
    main()
