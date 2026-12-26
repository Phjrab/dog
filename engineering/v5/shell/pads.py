"""Conformal shoes between the Orin cradle and the V5 panels. Millimetres."""
from __future__ import annotations
import csv
import io
import zipfile
from itertools import combinations, product

import numpy as np
import trimesh
from mounts import HERE, OUT, solid, assembly, slab, to_tri, cyl, combine
from build import body_layers, block, BODY_SEAM

SEAT = .35       # cradle underside to removable packing
CHEEK = .35      # outboard slip fit on both rails
FOOT = .65       # vertical room for soft packing conforming to the shell
STROKE = 180.
OMIT = {'DC_elbow', 'Tail_cleat', 'Tail_link_path', 'XL330_Tail', 'Tail_spindle'}
LOCATIONS = [('front',-7.,9.,(53.5,65.5)), ('rear',38.5,12.,(46.5,61.5))]


def interval(sign,a,b):
    return (a,b) if sign==1 else (-b,-a)


def make_one(sign,location,inner,zt):
    panel,y,depth,feet=location
    a,b=y-depth/2,y+depth/2
    def box(xlo,xhi,zlo,zhi):
        return slab(*interval(sign,xlo,xhi),a,b,zlo,zhi)

    # Print the flat Y section on the bed. The rail rests on the upper seat.
    top=zt-SEAT
    seat=box(49.5,58.25,top-3.2,top)
    cheek=box(55+CHEEK,58.25,top-1.5,zt+4.5)
    # A thin conformal sole follows the sloping bottom, instead of a stepped foot.
    foot=box(*feet,0.,zt-8.)-inner.translate((0,0,FOOT+3.4))
    # Slanted open web. Retain solid ribs at both edges of the through-window.
    front=(panel=='front')
    low=59.4 if front else 54.
    high=53.6
    low_z=11.5 if front else 7.
    bottom=box(low-4.,low+4.,0.,low_z)
    shoulder=box(high-4.,high+4.,top-3.7,top-2.8)
    web=(bottom+shoulder).hull()
    web_low=20.5 if front else 15.
    web_high=top-7.5
    def center(z):
        u=(z-low_z)/(top-3.7-low_z)
        return sign*((1.-u)*low + u*high)
    hole=combine(*(cyl((center(z),y,z),1,1.55,depth+4,28)
                   for z in (web_low,web_high))).hull()
    whole=(combine(seat,cheek,web,foot)^inner.translate((0,0,FOOT)))-hole
    return whole.simplify(.008)


def read_mesh(path):
    mesh=trimesh.load_mesh(path)
    if not mesh.is_volume or mesh.body_count!=1:
        raise ValueError(path)
    return solid(mesh)


def stl(obj,angle):
    rotated=obj.rotate((angle,0,0))
    x,y,z,X,Y,Z=rotated.bounding_box()
    placed=rotated.translate((128.-(x+X)/2,128.-(y+Y)/2,-z))
    data=to_tri(placed).export(file_type='stl')
    t=trimesh.load_mesh(io.BytesIO(data),file_type='stl')
    if not t.is_volume or t.body_count!=1 or abs(t.volume-obj.volume())>.03:
        raise ValueError('Pad STL topology or round-trip volume')
    if abs(t.bounds[0,2])>.001 or t.bounds.min()<-.001 or t.bounds.max()>256.001:
        raise ValueError('Plate position')
    return data


def contacts(obj,body,cradle,side,location,zt):
    panel,y,depth,feet=location
    sign=-1 if side=='L' else 1
    def grid(xlim):
        return product(sign*np.linspace(xlim[0]+.4,xlim[1]-.4,7),
                       np.linspace(y-depth/2+.4,y+depth/2-.4,5))
    def zfirst(m,x,y,start,end):
        hits=m.ray_cast((x,y,start),(x,y,end))
        if not hits:
            raise ValueError((panel,x,y,start,end))
        return hits[0].position[2]
    floor=[]
    for x,dy in grid(feet):
        f=zfirst(body,x,dy,zt,-2.)
        p=zfirst(obj,x,dy,-2.,zt)
        floor.append(p-f)
    top=[]
    for x,dy in grid((49.5,55.)):
        c=zfirst(cradle,x,dy,zt-1.,zt+2.)
        p=zfirst(obj,x,dy,zt+1.,zt-5.)
        top.append(c-p)
    # At +1.5 above the underside the rounded corners are outside these stations.
    edge=[]
    for dy in np.linspace(y-depth/2+.4,y+depth/2-.4,5):
        h=zt+1.5
        p=obj.ray_cast((sign*54.,dy,h),(sign*59.,dy,h))[0]
        c=cradle.ray_cast((sign*56.,dy,h),(sign*52.,dy,h))[0]
        edge.append(sign*(p.position[0]-c.position[0]))
    for target,data in [(FOOT,floor),(SEAT,top),(CHEEK,edge)]:
        if np.max(np.abs(np.array(data)-target))>.025:
            raise ValueError((panel,side,'packing allowance',target,min(data),max(data)))
    return [*map(float,(min(floor),max(floor),min(top),max(top),min(edge),max(edge)))]


def sweep(obj):
    x,y,z,X,Y,Z=obj.bounding_box()
    return slab(x,X,y,Y+STROKE,z,Z)


def export():
    layers=body_layers()
    fit=[]
    checks=[]
    def check(v,mode,part,test,name,m,n):
        gap=m.min_gap(n,6.)
        vol=abs((m^n).volume())
        checks.append([v,mode,part,test,name,round(gap,5),round(vol,6)])
        if vol>1e-5 or gap<.05:
            raise ValueError(checks[-1])
        return gap

    with zipfile.ZipFile(HERE/'pad-parts.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for v in ('A','B'):
            frame={k:p.m for k,p in assembly(v).items()}
            cradle=frame['Orin_cradle']
            zt=cradle.bounding_box()[2]
            board=sweep(frame['Orin_Nano_P3766'])
            rail_y=15.5 if v=='A' else 17.5
            gauge=combine(*(cyl((x,rail_y+2.5+dy,zt-2.),2,3.,4.,60)
                           for x,dy in product((-46.,46.),(-29.,29.))))
            for mode,lvl in [('print',-1.6),('felt',-3.7)]:
                skin={k:read_mesh(OUT/f'{mode}-{k}.stl') for k in ('body','head','tail','head-mount','tail-mount')}
                objs={}
                prefix=f'{v}-{mode}'
                for location,side in product(LOCATIONS,('L','R')):
                    panel,y,depth,feet=location
                    sign=-1 if side=='L' else 1
                    name=panel+'-'+side
                    part=make_one(sign,location,layers[lvl],zt)
                    mesh=to_tri(part)
                    if not mesh.is_volume or mesh.body_count!=1:
                        raise ValueError(('pad volume',prefix,name,mesh.body_count))
                    objs[name]=part
                # Reload the requested common-coordinate set of four discrete solids.
                dest=OUT/f'{prefix}-pads.stl'
                to_tri(combine(*objs.values())).export(dest)
                group=trimesh.load_mesh(dest)
                if not group.is_volume or group.body_count!=4:
                    raise ValueError(('set topology',dest))
                for t in group.split(only_watertight=False):
                    x,y,_=t.centroid
                    side='L' if x<0 else 'R'
                    panel='front' if y<BODY_SEAM else 'rear'
                    name=panel+'-'+side
                    if not t.is_volume or abs(objs[name].volume()-t.volume)>.03:
                        raise ValueError(name)
                    objs[name]=solid(t)
                for location,side in product(LOCATIONS,('L','R')):
                    panel,y,depth,feet=location
                    name=panel+'-'+side
                    obj=objs[name]
                    data=stl(obj,-90. if panel=='front' else 90.)
                    z.writestr(f'{prefix}/{name}.stl',data)
                    vertical=contacts(obj,skin['body'],cradle,side,location,zt)
                    gaps={}
                    for other,m in {**frame,**skin}.items():
                        gaps[other]=check(v,mode,name,'neutral',other,obj,m)
                    check(v,mode,name,'optional_screw_gauge','underside_D6_H4',obj,gauge)
                    moving_gap=check(v,mode,name,'board_plus_Y_180','Orin_Nano_P3766',obj,board)
                    if panel=='rear':
                        # Three enclosing translating boxes, split below and at the
                        # underside of the rail so the lateral cheek stays outboard.
                        x1,y1,z1,x2,y2,z2=obj.bounding_box()
                        xlo,xhi=interval(-1 if side=='L' else 1,55+CHEEK,58.25)
                        broad=slab(x1,x2,y1,y2+STROKE,z1,zt-6.)
                        upper=slab(*interval(-1 if side=='L' else 1,49.5,58.25),
                                   y1,y2+STROKE,zt-6.,zt-SEAT)
                        lip=slab(xlo,xhi,y1,y2+STROKE,zt-SEAT,z2)
                        moving=broad+upper+lip
                        if abs((obj-moving).volume())>.003:
                            raise ValueError('Rear swept boxes omit material')
                        fixed={k:m for k,m in frame.items() if k not in OMIT}
                        fixed['underside_D6_H4']=gauge
                        fixed.update({k:m for k,m in skin.items() if k in ('head','head-mount')})
                        fixed['front']=skin['body'].trim_by_plane((0,-1,0),-BODY_SEAM)
                        fixed.update({k:m for k,m in objs.items() if k.startswith('front')})
                        for other,m in fixed.items():
                            check(v,mode,name,'rear_pad_plus_Y_180',other,moving,m)
                    seam_dist=abs(y-BODY_SEAM)-depth/2
                    misc={k:g for k,g in gaps.items() if k not in ('Orin_cradle','body')}
                    vals=[depth*5.5,(feet[1]-feet[0])*depth,seam_dist,*vertical,
                          gaps['body'],gaps['Orin_cradle'],min(misc.values()),moving_gap,
                          obj.volume()*.0012]
                    fit.append([v,mode,name,min(misc,key=misc.get),*[round(x,5) for x in vals]])
                    print(prefix,name,'gap',round(gaps['body'],4),'closest',min(misc,key=misc.get),round(min(misc.values()),3),
                          'board',round(moving_gap,4),'mass',round(vals[-1],2),flush=True)
                for (n,a),(k,b) in combinations(objs.items(),2):
                    check(v,mode,n,'pad_pair',k,a,b)
    with (HERE/'pad-fit.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['frame','cover','pad','nearest_except_seats','top_xy_mm2','foot_xy_mm2','seam_gap_mm',
                    'foot_dz_min_mm','foot_dz_max_mm','seat_dz_min_mm','seat_dz_max_mm','cheek_dx_min_mm','cheek_dx_max_mm',
                    'body_gap_mm','cradle_gap_mm','other_gap_cap6_mm','board_sweep_gap_mm','solid_g_at_1.20'])
        w.writerows(fit)
    with (HERE/'pad-checks.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['frame','cover','pad','test','other','gap_capped_at_6_mm','intersection_mm3'])
        w.writerows(checks)

if __name__=='__main__':
    export()
