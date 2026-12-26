"""Sampled interference checks on the manufacturing STL skins and shared m-rep solids, in mm.
Rigidly equivalent positions are memoized for the head and tail separately.
"""
from inspect_model import *
from geometry import source
from collections import defaultdict
import time

OUT=ROOT/'outputs'
EPS=1e-4
CAP=4.
def pair(x,y):
    g=x.min_gap(y,CAP)
    # min_gap in manifold3d is the boundary distance. Check enclosed solids as well.
    vol=0
    if g<1e-6 or bounds_enclosed(x.bounding_box(),y.bounding_box()):
        z=x^y
        vol=z.volume()
        if z.status()!=md.Error.NoError or vol < -EPS:raise ValueError(str(z.status())+' volume '+str(vol))
    return float(g),max(0.,vol)
def bounds_enclosed(x,y):
    return any(all(u[i]<=v[i] and u[i+3]>=v[i+3] for i in range(3)) for u,v in ((x,y),(y,x)))
def measure(ps,v):
    p=[a.m for a in ps.values() if a.kind=='frame']
    frame=combine(*p)
    bounds=np.array(frame.bounding_box())
    # Stationary battery, board, supporting structure, servo and power envelopes, excluding flexible runs.
    core=[a for a in ps.values() if a.group=='fixed' and a.kind!='wiring']
    cc=np.array([a.m.bounding_box() for a in core])
    orig=source('body')
    outside={a.name:round((a.m-orig).volume(),5) for a in core}
    b=ps['Orin_Nano_P3766'].m
    plenum=min(a.m.bounding_box()[2] for a in ps.values() if a.name in ['PMM_mount','Pack_basket'] and a.m.bounding_box()[2]>b.bounding_box()[5])-b.bounding_box()[5]
    return dict(parts=len(ps),structural_parts=len(p),frame_span_mm=np.round(bounds[3:]-bounds[:3],3).tolist(),
             frame_cm3=round(sum(x.volume() for x in p)*.001,3),fixed_core_span_mm=(cc[:,3:].max(axis=0)-cc[:,:3].min(axis=0)).round(3).tolist(),
             outside_V3_body_mm3=outside,min_stack_above_board_mm=round(plenum,3))
def rel(p,m,angles,part):
    a,b,c,t=angles
    if part=='body':return m
    if part=='tail':return move(m,TAIL,-t)
    return m.translate(-PIVOT).rotate((0,0,-a)).rotate((-b,0,0)).rotate((0,-c,0)).translate(PIVOT)
def sweep():
    for i,ang in enumerate(itertools.product(range(-30,31,5),range(-15,16,5),range(-12,13,3)),1):yield ('head',i,(*ang,0))
    for i,t in enumerate(range(-18,19),1):yield ('tail',i,(0,0,0,t))
    with (ROOT/'motion/greeting-poses.csv').open() as f:
        for r in csv.DictReader(f):yield ('movie',int(r['frame']),tuple(float(r[k+'_deg']) for k in ('yaw','pitch','roll','wag')))
def service(ps,v,ex,w):
    # Unplugged, only the board envelope slides, rear panel demounted. Test with tail unit retained/removed.
    for rm in (0,1,2):
        omit={'Orin_Nano_P3766','DC_elbow'}
        if rm:omit.update(['Tail_cleat','Tail_link_path','XL330_Tail','Tail_spindle'])
        fixed={p.name:p.m for p in ps.values() if p.name not in omit}
        # X fixed, front shell left installed. Full stroke union is an exact box.
        for mode,e in ex.items():
            front=e['body'].trim_by_plane((0,-1,0),.5)
            rest={**fixed, 'front_shell_Y_below_minus0.5':front,'head':e['head']}
            if rm<2:rest['tail']=e['tail']
            org=ps['Orin_Nano_P3766'].m.bounding_box()
            span=np.subtract(org[3:],org[:3]); span[1]+=180
            swept=block(np.array(org[:3])+span/2,span)
            for name,m in rest.items():
                g,x=pair(swept,m)
                w.writerow([v,mode,('rear_panel_off','rear_and_drive_off','rear_drive_and_plume_off')[rm],name,round(g,5),round(x,4)])
def main():
    modes=['print','felt']; ex={m:skins(m) for m in modes}
    bodymap={'head':'head','tail':'tail','body':'fixed'}
    begin=time.monotonic()
    report={}
    with (OUT/'pairs.csv').open('w',newline='') as f,(OUT/'poses.csv').open('w',newline='') as h,(OUT/'service.csv').open('w',newline='') as g:
        w=csv.writer(f);q=csv.writer(h);s=csv.writer(g)
        w.writerow(['version','mode','part_1','part_2','min_gap_capped4_mm','max_common_mm3','gap_pose','worst_overlap_pose','unique_relative_samples'])
        q.writerow(['version','sweep','index','yaw','pitch','roll','tail','internal_max_common_mm3','print_min_gap_capped4_mm','print_max_common_mm3','felt_min_gap_capped4_mm','felt_max_common_mm3'])
        s.writerow(['version','mode','setup','fixed_part','gap_capped4_mm','sweep_common_mm3'])
        for v in 'AB':
            ps=assembly(v)
            prof=report[v]=measure(ps,v)
            print(v,prof,flush=True)
            service(ps,v,ex,s)
            records={}; cache={}; hits=set()
            # Symmetric conservative swept bounds for parts with independent head and tail motions.
            env={}
            for name,p in ps.items():
                if p.group=='fixed': env[name]=p.m.bounding_box()
                else:
                    corners=np.array(list(itertools.product(*zip(p.m.bounding_box()[:3],p.m.bounding_box()[3:]))))
                    if p.group=='tail':
                        env[name]=(44,116,60,60,132,73)
                    else:
                        r=np.linalg.norm(corners-PIVOT,axis=1).max()
                        env[name]=(*list(PIVOT-r),*list(PIVOT+r))
            def assess(mode,p,other,ag,bg,ang,pose,calc):
                key=mode,p,other
                a,b,c,t=ang
                groups={ag,bg}
                if ag==bg:which=()
                else:which=(a if groups&{'yaw','pitch','head'} else 0,b if groups&{'pitch','head'} else 0,c if 'head' in groups else 0,t if 'tail' in groups else 0)
                k=key,which
                if k not in cache:
                    gap,x=cache[k]=calc()
                    rec=records.setdefault(key,[CAP+1,-1,None,None,0])
                    rec[4]+=1
                    if gap<rec[0]:rec[0]=gap;rec[2]=pose
                    if x>rec[1]:rec[1]=x;rec[3]=pose
                    if x>EPS and key not in hits:print(v,key,pose,round(x,5),flush=True);hits.add(key)
                return cache[k]
            for kind,index,ang in sweep():
                pos={p.name:p.posed(*ang) for p in ps.values()}
                pose=kind+'_'+str(index)
                def check(p,r):
                    x,y=env[p.name],env[r.name]
                    if any(x[i]-y[i+3]>CAP or y[i]-x[i+3]>CAP for i in range(3)):return CAP,0.
                    return pair(pos[p.name],pos[r.name])
                common=max(assess('internal',p.name,r.name,p.group,r.group,ang,pose,lambda:check(p,r))[1] for p,r in itertools.combinations(ps.values(),2))
                row=[v,kind,index,*ang,round(common,6)]
                relative={}
                for mode in modes:
                    pairs=[]
                    for part,m in ex[mode].items():
                        for name,p in ps.items():
                            def check_shell():
                                if (part,name) not in relative:relative[part,name]=rel(p,pos[name],ang,part)
                                return pair(m,relative[part,name])
                            pairs.append(assess(mode,name,part,p.group,bodymap[part],ang,pose,check_shell))
                    row+=[round(min(r[0] for r in pairs),5),round(max(r[1] for r in pairs),6)]
                q.writerow(row)
                if index%200==0:print(v,pose,round(time.monotonic()-begin,1),len(cache),flush=True)
            for key,(gap,over,i,j,n) in sorted(records.items()):
                w.writerow([v,*key,round(gap,6),round(over,6),i,j,n])
            for typ in ['internal',*modes]:
                pool={k:x for k,x in records.items() if k[0]==typ}
                gap,key=min((x[0],k) for k,x in pool.items())
                prof[typ]=dict(min_gap_mm=round(gap,5),near_pair=key[1:],pose=pool[key][2],max_overlap_mm3=round(max(x[1] for x in pool.values()),6),colliding_pairs=sum(x[1]>EPS for x in pool.values()))
            print(v,prof['internal'],prof['print'],prof['felt'],flush=True)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    if any(p[m]['colliding_pairs'] for p in report.values() for m in ['internal',*modes]): raise SystemExit('Collision detected')
if __name__=='__main__':main()
