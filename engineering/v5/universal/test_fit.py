"""Use the R2 controller transforms, including independently rotating pinions."""
from housing import *
import csv,io,zipfile,argparse
from itertools import combinations
sys.path.insert(0,str(V5/'revision'))
from revision.verify import relative,group,samples,bounds_enclosed
from layout.check_bp import pair,span
from frame import md

def shell(folder):
    if folder==BASE:
        skins={k:read(V5/('thermal' if k=='body' else 'shell')/'assembled'/f'print-{k}.stl') for k in ('head','body','tail')}
        for k in ['intake','left','right']:
            skins[k]=read(V5/'thermal/assembled'/f'print-{k}.stl')
        return skins
    with zipfile.ZipFile(folder/'reference-shells.zip') as z:
        return {k:solid(trimesh.load_mesh(io.BytesIO(z.read(k+'.stl')),file_type='stl')) for k in ('head','body','tail')}

def moving(m,g,n,h):
    # The stock R2 transforms permit one object to be held still in its own frame.
    A,tags=relative(g,h)
    b=np.array(m.bounding_box())
    lo,hi=b[:3],b[3:]
    target=np.array(n.bounding_box())
    centre=A[:,:,:3]@((lo+hi)/2)+A[:,:,3]
    half=np.abs(A[:,:,:3])@((hi-lo)/2)
    pending=np.flatnonzero(np.all((centre+half>=target[:3]-1e-5)&(centre-half<=target[3:]+1e-5),axis=1))
    radius=np.linalg.norm((hi-lo)/2)
    checks=0
    worst=0.
    at=''
    while len(pending):
        i=pending[0]
        pending=pending[1:]
        checks+=1
        obj=m.transform(A[i])
        distance=obj.min_gap(n,24.)
        if distance<1.e-6 or bounds_enclosed(obj.bounding_box(),n.bounding_box()):
            overlap=obj^n
            vol=abs(overlap.volume())
            assert overlap.status()==md.Error.NoError
            if vol>worst:worst,at=vol,tags[i]
            if vol>1.e-9:continue
        if distance>.02 and len(pending)>1:
            shift=np.linalg.norm(centre[pending]-centre[i],axis=1)
            turn=np.linalg.norm(A[pending,:,:3]-A[i,:,:3],axis=(1,2))
            pending=pending[shift+turn*radius>=distance-.002]
    return len(A),checks,at,round(worst,7)

def write(dest,name,fields,rows):
    with (dest/name).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(fields)
        w.writerows(rows)

def run(profiles,dest):
    ps=merged()
    fit=[]; motion=[]; joints=[]; service=[]; negative=[]; installed=[]
    # The camera includes a separate projecting lens and a narrow lead.
    cam=(box(27.6,-83.9,227.15,15.,61.,19.5)
         +pipe((27.6,-120.7,239.15),(27.6,-64.2,239.15),6.4)
         +box(27.6,-81.,211.,4.,54.,16.5)).m
    for profile in profiles:
        shells=shell(profile)
        targets={k:p.m for k,p in ps.items()}
        targets.update(shells)
        types={k:group(p) for k,p in ps.items()}
        types.update({k:k if k in ('head','tail') else 'fixed' for k in shells})
        label=profile.name
        for s,d in objects(profile):
            g='fixed' if s.module=='body' else s.module
            skin=shells[s.module]
            gap=pair(d['housing'],d['shoe'])
            before=pair(s.custom(source(s,BASE)),skin)
            after=pair(d['shoe'],skin)
            joints.append([label,s.tag,g,*gap,*before,*after])
            # Withdrawal axes are checked against all new structures.
            for k,m in d.items():
                name=s.tag+'_'+k
                for n,t in targets.items():
                    fit.append([label,name,n,*pair(m,t)])
                    if g!=types[n]:
                        motion.append([label,name,n,*moving(m,g,t,types[n])])
                for n in ('Eye_camera','Orin_Nano_P3766','RRC2054'):
                    travel=50. if n=='Eye_camera' else 180.
                    gauge=cam if n=='Eye_camera' else span(ps[n].m,travel)
                    rows=installed if n=='Orin_Nano_P3766' and s.module=='tail' else service
                    rows.append([label,name,n,travel,*pair(m,gauge)])
                targets[name]=m
                types[name]=g
            # Positive control for the seated cross pin. Slide only the tongue.
            positive=pair(d['shoe'].translate(1.*s.axis),d['bolt'])[1]
            # Conservative extension of the tongue by 7 mm; the global shell
            # is not installed for this bench test.
            gauge=s.slab(-3,3,-2.95,11.9).m
            free=pair(gauge,d['housing'])
            negative.append([label,s.tag,positive,*free])
            print(label,s.tag,'fit',gap,'skin',after,'retained',round(positive,3),flush=True)
    write(dest,'fit.csv',['profile','new','against','gap_cap10_mm','mm3'],fit)
    write(dest,'motion.csv',['profile','new','against','relative_poses','mesh_checks','worst_pose','mm3'],motion)
    write(dest,'interfaces.csv',['profile','joint','group','housing_to_shoe_mm','intersection_mm3','unadapted_mm',
                                'unadapted_mm3','adapted_mm','adapted_mm3'],joints)
    write(dest,'remove-tail-first.csv',['profile','new','withdrawal','travel_Y_mm','gap_cap10_mm','mm3'],installed)
    write(dest,'service.csv',['profile','new','withdrawal','travel_Y_mm','gap_cap10_mm','mm3'],service)
    write(dest,'capture.csv',['profile','joint','bolt_vs_shoe_plus1_mm3','unlocked_gauge_mm','unlocked_mm3'],negative)
    print('rows',len(fit),len(motion),len(service),'poses',len(samples),sum(r[3] for r in motion),sum(r[4] for r in motion),flush=True)
    issues=[r for r in fit+motion+service+negative if r[-1]>.0001]+[r for r in negative if r[2]<.001]
    if issues:raise ValueError(issues[:12])
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--profile',type=Path)
    args=parser.parse_args()
    if args.profile:run([args.profile],HERE/'trial'/args.profile.name)
    else:run([BASE,WIDE],HERE)
