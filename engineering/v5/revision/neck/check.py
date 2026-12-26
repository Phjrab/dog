"""N1 mechanical sweep. Gear pinions have independent relative rotations."""
from upgrade import HERE,V5,GEARS,Input,teeth,upgrade,eco,move,PIVOT,np,math,BACKLASH,MODULE,PRESSURE
import csv,time,json
from functools import lru_cache
from shapely.geometry import Polygon
from frame import solid,trimesh,md
from validate import sweep,bounds_enclosed
from module_checks import shell_parts

EPS=.0001
def csv_file(name,fields,rows):
    with (HERE/name).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(fields);w.writerows(rows)


def profile(name,q):
    axis,z,_,_,center,pin=GEARS[name]
    ang=math.radians(q);c,s=math.cos(ang),math.sin(ang)
    return Polygon(teeth(z,pin)@np.array([[c,s],[-s,c]])+np.array([0.,center[2]]))


def mesh_profiles():
    rows=[];summary={}
    for label,driver,driven,stop in [('pitch','Pitch_input','Pitch_wheel',15),('roll','Roll_pinion','Roll_wheel',12)]:
        n,m=GEARS[driver][1],GEARS[driven][1]
        ratio=m/n
        r=MODULE*n/2.
        radii=np.array([r,MODULE*m/2])
        shift=np.array([.5,-.5]) if n==20 else np.zeros(2)
        add=radii+MODULE*(1+shift)
        op=(np.sqrt(add**2-(radii*math.cos(PRESSURE))**2).sum()-radii.sum()*math.sin(PRESSURE))/(math.pi*MODULE*math.cos(PRESSURE))
        group=[]
        for i in range(-stop*10,stop*10+1):
            ang=i/10
            wheel=profile(driven,ang)
            pin=profile(driver,-ratio*ang)
            gap=wheel.distance(pin)
            assert gap>0,(label,ang)
            # Turn each flank toward load. A .015 mm margin on either side brackets first contact.
            for sign in (-1,1):
                near=-ratio*ang+math.degrees(sign*(BACKLASH/2-.015)/r)
                far=-ratio*ang+math.degrees(sign*(BACKLASH/2+.015)/r)
                assert not wheel.intersects(profile(driver,near)),(label,ang,near)
                assert wheel.intersects(profile(driver,far)),(label,ang,far)
            rows.append([label,ang,round(-ratio*ang,5),round(gap,6),0.,1])
            group.append(gap)
        summary[label]=dict(samples=len(group),teeth=[n,m],ratio=ratio,transverse_contact_ratio=round(op,5),
                 min_gap_mm=round(min(group),6),max_gap_mm=round(max(group),6),max_planar_overlap_mm2=0.,
                 flank_bracket_mm=[.035,.065])
    csv_file('mesh.csv',['axis','output_deg','input_deg','flank_gap_mm','overlap_mm2','contact_bracket_both_flanks'],rows)
    return summary


def motion():
    old=eco.merged('BP')
    ps=upgrade(old)
    h1=set(eco.modules_for('BP')['H1'])|set(ps).difference(old)
    kinds={n:(('px' if p.axis=='X' else 'ry') if isinstance(p,Input) else p.group) for n,p in ps.items()}
    bodies={}
    for mode in ('print','felt'):
        ext=shell_parts('B',mode)
        ext['body']=solid(trimesh.load_mesh(V5/'thermal'/'assembled'/f'{mode}-body.stl'))
        for component in ('intake','left','right'):
            ext['duct-'+component]=solid(trimesh.load_mesh(V5/'thermal'/'assembled'/f'{mode}-{component}.stl'))
        for k,m in ext.items():
            label=mode+'_'+k
            bodies[label]=m
            kinds[label]='head' if k.startswith('head') else ('tail' if k.startswith('tail') else 'fixed')
    def shape(n):
        return bodies[n] if n in bodies else ps[n].m
    @lru_cache(None)
    def representatives(g,h):
        # Joint angles shared by two rigid bodies cancel. Inputs spin with respect to the servo case.
        if g==h:return [('neutral',(0.,0.,0.,0.))]
        both={g,h}
        use_yaw=bool({'fixed','tail'}&both) and bool({'yaw','pitch','head','px','ry'}&both)
        use_pitch=bool({'px'}&both) or (bool({'pitch','head','ry'}&both) and bool({'fixed','yaw','tail'}&both))
        use_roll=bool({'ry'}&both) or 'head' in both
        use_tail='tail' in both
        distinct={}
        for source,idx,(a,b,c,t) in sweep():
            k=(a if use_yaw else 0,b if use_pitch else 0,c if use_roll else 0,t if use_tail else 0)
            distinct.setdefault(k,source+'_'+str(idx))
        return [(k,q) for q,k in distinct.items()]
    @lru_cache(100)
    def pose(n,ang):
        a,b,c,t=ang
        if n not in bodies:return ps[n].posed(a,b,c,t)
        raise RuntimeError(n)
    def checkpair(n,m):
        g,h=kinds[n],kinds[m]
        pairs=representatives(g,h)
        closest=4.;worst=0.;near='cap';where='-';checked=0
        q=shape(m)
        for tag,ang in pairs:
            a,b,c,t=ang
            # Inverse map to the local shell to avoid transforming 100k shell triangles.
            if g==h:
                p=shape(n)
            elif m in bodies:
                p=pose(n,ang)
                if h=='head':
                    p=p.translate(-PIVOT).rotate((-b,0,0)).rotate((0,-c,0)).translate(PIVOT)
                elif h=='tail':
                    from frame import TAIL
                    p=move(p,TAIL,-t)
            else:
                p,q=pose(n,ang),pose(m,ang)
            u,v=p.bounding_box(),q.bounding_box()
            if any(u[j]>v[j+3]+closest or v[j]>u[j+3]+closest for j in range(3)):continue
            gap=p.min_gap(q,max(1.e-6,closest))
            checked+=1
            if gap<closest: closest,near=gap,tag
            # Boundary distance alone misses a part completely enclosed in another.
            if gap<1.e-6 or bounds_enclosed(u,v):
                common=p^q
                volume=abs(common.volume())
                assert common.status()==md.Error.NoError,(n,m,tag,common.status())
                if volume>worst:worst,where=volume,tag
        return [n,m,len(pairs),checked,round(closest,6),near,round(worst,7),where]
    rows=[];fails=[]
    for n in sorted(h1):
        for m in [*ps,*bodies]:
            if n==m or (m in h1 and n>m):continue
            row=checkpair(n,m)
            rows.append(row)
            if row[6]>EPS:fails.append(row);print('HIT',row,flush=True)
        print(n,len(rows),round(time.monotonic()-started,2),flush=True)
    csv_file('motion.csv',['part','other','relative_poses','narrow_phase','gap_capped_4mm','nearest','max_common_mm3','worst'],rows)
    return dict(neck_parts=len(h1),pairs=len(rows),poses=len(list(sweep())),relative_samples=sum(r[2] for r in rows),
        narrow_phase=sum(r[3] for r in rows),max_common_mm3=max(r[6] for r in rows),failures=fails)


if __name__=='__main__':
    started=time.monotonic()
    report=mesh_profiles()
    print(report,flush=True)
    report['motion']=motion()
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report,flush=True)
    assert not report['motion']['failures']
