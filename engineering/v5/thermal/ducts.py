"""Rear-panel intake and independent left/right fin exhausts for the Orin dev kit.
Run with the V5 CAD environment. mm; Y rear, Z up. Flow direction is an assumption to test.
"""
import sys,math,csv,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'design'))
from frame import *
from geometry import source,closed_main
from build import body_layers,BODY_SEAM
from pack import write_3mf,oriented
from module_checks import shell_parts
import bprime,eco,interfaces
from validate import pair
def section_points(st,margin):
    s,u,v,w,h,r=st
    pts=[]
    for angle,dx,dy in [(0,1,1),(90,-1,1),(180,-1,-1),(270,1,-1)]:
        for deg in np.linspace(angle,angle+90,13):
            a=math.radians(deg)
            pts.append([u+dx*(w*.5-r)+(r+margin)*math.cos(a),v+dy*(h*.5-r)+(r+margin)*math.sin(a),s])
    return np.array(pts)
def loft(stations,margin=0.):
    pts=np.vstack([section_points(sec,margin) for sec in stations])
    n=52;m=len(stations);faces=[]
    for j in range(m-1):
        for i in range(n):
            p=j*n+i;q=j*n+(i+1)%n
            faces.extend([[p,q,q+n],[p,q+n,p+n]])
    e=n*(m-1)
    for i in range(1,n-1):
        faces.extend([[0,i+1,i],[e,e+i,e+i+1]])
    mesh=trimesh.Trimesh(pts,faces,process=True)
    if not mesh.is_volume:raise ValueError('loft')
    return solid(mesh)
def wall(stations,t=1.6):
    a=loft(stations,t)
    ext=[list(r) for r in stations]
    ext.insert(0,[ext[0][0]-1,*ext[0][1:]])
    ext.append([ext[-1][0]+1,*ext[-1][1:]])
    return a-loft(ext)
def bodies(v):
    bz,cy=(59.,15.5) if v=='A' else (53.5,17.5)
    z=bz+34.766
    y=cy+15.51
    # Stepped louvres in the upper back, X[-42.2,6.2], Y[54.5,77.5].
    slits=combine(*[combine(*(cyl((x,yy,146),2,2.2,84,36) for yy in [56.7,75.3])).hull() for x in np.arange(-40.,5.,5.5)])
    a=wall([(z+1.2,-2.,y,39.4,39.4,19.6),(z+3.8,-2.,y,39.4,39.4,19.6),
        (z+10,-4.,y+4,44.,44.,18.),(z+17,-9.,y+12,52.,48.,14.),
        (z+23,-14.,y+20,55.,47.,12.),(z+29,-17.,63.,55.,32.,6.),
        (z+36,-18.,66.,54.,28.,4.),(182.,-18.,66.,54.,28.,4.)])
    ducts={'intake':a}
    for sign,name in [(-1,'left'),(1,'right')]:
        x=30.9 if sign<0 else 26.9
        ch=wall([(x+1.,y,z-7.9,38.2,13.8,1.4),(x+4.,y,z-7.9,38.2,13.8,1.4),
              (50.,y-2,z-7.9,39.,14.6,1.4),(63.,25.,z-9.,39.,18.,1.7),
              (77.,20.2,73.8,37.5,23.,1.9),(91.,19.65,72.,36.9,23.8,1.8),(125.,19.65,72.,36.9,23.8,1.8)],1.35)
        ducts[name]=ch.transform(np.array([[0,0,sign,0],[1,0,0,0],[0,1,0,0]],float))
    return slits,ducts
def save(name,m,d):
    m=m.simplify(.006)
    assert len(m.decompose())==1,(name,len(m.decompose()))
    p=d/(name+'.stl')
    to_tri(m).export(p)
    q=trimesh.load_mesh(p)
    assert q.is_volume and q.body_count==1,(p,q.is_volume,q.body_count)
    return solid(q)
def run():
    layers=body_layers()
    d=HERE/'assembled';d.mkdir(exist_ok=True)
    rows=[];errors=[]
    def inspect(v,mode,n,other,a,b):
        gap,cv=pair(a,b)
        rows.append([v,mode,n,other,round(gap,5),round(cv,6)])
        if cv>.0001:print('FAIL',rows[-1],flush=True);errors.append(rows[-1])
    for v in ['BP','A']:
        slits,raw=bodies(v)
        base=bprime.merged() if v=='BP' else interfaces.merged(v)
        low=eco.merged(v)
        both={**base,**{n:p for n,p in low.items() if n not in base}}
        for mode in ('print','felt'):
            target=HERE/mode;target.mkdir(exist_ok=True)
            surfaces=shell_parts('B' if v=='BP' else 'A',mode)
            # Test the cut faces at the grille, not projections through the curved elbow.
            inlet_cut=surfaces['body']^slits
            assert len(inlet_cut.decompose())==9
            skin=surfaces['body']-slits
            inside=layers[-1.6 if mode=='print' else -3.7]
            if v=='BP':
                skin=save(mode+'-body',skin,d)
                back=skin.trim_by_plane((0,1,0),BODY_SEAM)
                angle=90
                def on_bed(m,angle):
                    lo=np.array(m.rotate([angle,0.,0.]).bounding_box())
                    return to_tri(oriented(m,angle,[-(lo[0]+lo[3])/2+128,-(lo[1]+lo[4])/2+128,-lo[2]]))
                write_3mf(target/'04-back-vented.3mf',{0:on_bed(back,angle)})
            surfaces['body']=skin
            checks={}
            for n,m in raw.items():
                shift={'left':[1.35,0.,0.],'right':[-1.35,0.,0.],'intake':[0.,0.,-1.5]}[n]
                shell=closed_main(m^inside.translate(shift))
                name=mode+'-'+('A-' if v=='A' else '')+n
                g=save(name,shell,d);checks[n]=g
                print(v,name,round(g.volume(),1),g.bounding_box(),flush=True)
                for k,p in both.items():
                    # Composite bbox replaced by real OEM solid check in oem_check.py.
                    if k=='Orin_Nano_P3766':continue
                    inspect(v,mode,n,k,g,p.m)
                for k,b in surfaces.items():inspect(v,mode,n,k,g,b)
                inspect(v,mode,n,'inlet_ports',g,inlet_cut)
                if v=='BP':
                    write_3mf(target/(n+'.3mf'),{0:on_bed(shell,0)})
            for (n,p),(k,q) in itertools.combinations(checks.items(),2):inspect(v,mode,n,k,p,q)
    with (HERE/'clearance.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['body','cover','duct','obstacle','gap_cap4_mm','overlap_mm3']);w.writerows(rows)
    if errors:raise ValueError(len(errors))
if __name__=='__main__':run()
