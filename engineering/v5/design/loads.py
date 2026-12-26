"""First-pass joint load screen. mm model converted to SI.
Rotated mass centres and inertia tensors. No elastic or motor dynamics."""
from frame import *
from interfaces import merged
from scipy.spatial.transform import Rotation
from validate import sweep

def modes(x):
    a,b,c,t=x.T
    rz,rx,ry,rt=[Rotation.from_euler(axis,ang[:,None],degrees=True).as_matrix() for axis,ang in zip('zxyz',(a,b,c,t))]
    pitch=rz@rx
    return dict(yaw=rz,pitch=pitch,head=pitch@ry,tail=rt)
def simulate(mode,economy=False):
    # Each separate shape uses uniform density. Added mass allowances use the host component distribution.
    if economy:
        import eco
        ps=eco.merged('BP')
    else:ps=merged('A')
    out=ROOT/('economy/checks' if economy else 'outputs')
    out.mkdir(exist_ok=True,parents=True)
    parts=[]
    def put(n,group,m,grams=None,extra=0):
        tri=to_tri(m)
        tri.apply_scale(.001)
        mass=tri.volume*1200 if grams is None else grams/1000
        mass+=extra/1000
        inertia=tri.moment_inertia*mass/tri.volume
        pivot=TAIL if group=='tail' else PIVOT
        r=tri.center_mass-pivot*.001
        parts.append((n,group,mass,r,inertia))
    for name,p in ps.items():
        if p.group=='fixed':continue
        grams={'H1_release_1':1.2,'H1_release_2':1.2,'Eye_camera':12,'2XC430_PitchRoll':102,'Tail_spindle':3,'Roll_output':2}.get(name)
        if economy and name.startswith('MG92B_'):grams=14.
        extra={'Head_carrier':15,'H1_fork':8,'H1_PWM_fork':8}.get(name,0)
        put(name,p.group,p.m,grams,extra)
    for panel,group,felt in [('head','head',20),('tail','tail',6)]:
        for kind in ('','-mount'):
            path=ROOT/'shell'/'assembled'/f'{mode}-{panel}{kind}.stl'
            put(path.stem,group,solid(trimesh.load_mesh(path)),extra=felt if mode=='felt' and not kind else 0)
    with (out/f'mass-{mode}.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['item','group','g','relative_cg_x_mm','relative_cg_y_mm','relative_cg_z_mm'])
        for n,g,m,r,I in parts:w.writerow([n,g,round(m*1000,3),*(r*1000).round(3)])
    poses=list(sweep())
    angles=np.array([a for _,_,a in poses])
    rot=modes(angles)
    frame=np.array([k=='movie' for k,_,_ in poses])
    fps=24
    speed=np.abs(np.diff(angles[frame],axis=0)).max(axis=0)*fps
    axes=('yaw','pitch','roll','tail')
    dirs=[rot[group][:,:,ix] for group,ix in zip(('yaw','yaw','pitch','tail'),(2,0,1,2))]
    for j,(axis,d) in enumerate(zip(axes,dirs)):
        static=np.zeros((len(frame),3))
        dynamic=np.zeros((frame.sum(),3))
        weight=0.
        for n,g,m,r,I in parts:
            if g not in [('yaw','pitch','head'),('pitch','head'),('head',),('tail',)][j]:continue
            weight+=m
            R=rot[g]
            rr=R@r
            static+=np.cross(rr,[0,0,m*9.80665])
            # Angular momentum balance about a fixed common point. Axis translation is zero.
            Q=R[frame]
            QT=Q.transpose(0,2,1)
            pos=rr[frame]
            acc=np.gradient(np.gradient(pos,axis=0),axis=0)*fps**2
            W=np.gradient(Q,axis=0)*fps@QT
            W=.5*(W-W.transpose(0,2,1))
            omega=W[:,[2,0,1],[1,2,0]]
            H=((Q@I@QT)@omega[:,:,None])[:,:,0]
            dynamic+=np.cross(pos,m*acc)+np.gradient(H,axis=0)*fps
        gravity=np.abs((static*d).sum(axis=1)).max()
        accel=np.abs((dynamic*d[frame]).sum(axis=1)).max()
        stall=(.52,1.8,1.8,.52)[j]
        eta=(.85,.90,.75,.65)[j]
        ratio=1
        if economy:
            stall=round(3.1*.0980665,8)
            eta=(.85,.75,.75,.65)[j]
            ratio=(1,4,2,1)[j]
        total=2*(gravity+accel+.01)/(eta*ratio)
        row=[mode,axis,round(weight*1000,2),round(speed[j],2),round(gravity,6),round(accel,6),eta,round(total,5),stall,round(.2*stall,4),round(.2*stall/total,2)]
        if economy:
            row.extend([ratio,round(ratio*speed[j],2),round(ratio*np.abs(angles[:,j]).max(),2)])
        yield row
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--economy',action='store_true')
    economy=parser.parse_args().economy
    out=ROOT/('economy/checks' if economy else 'outputs')
    out.mkdir(exist_ok=True,parents=True)
    with (out/'torque.csv').open('w',newline='') as f:
        w=csv.writer(f)
        header=['skin','axis','moving_g','max_speed_deg_s','gravity_peak_Nm','dynamic_peak_Nm','eff_est','design_peak_Nm','stall_Nm','screen_20pct_Nm','screen_over_design']
        if economy:header.extend(['reduction','servo_max_deg_s','servo_abs_deg'])
        w.writerow(header)
        for mode in ('print','felt'):
            for row in simulate(mode,economy):w.writerow(row);print(row)
