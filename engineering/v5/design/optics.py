"""ArduCAM B0520. Rays through a nominal entrance pupil; output a separately selectable 01-face.
Ray field is a rectangular rectilinear H x V approximation, no lens distortion correction."""
from frame import *
from inspect_model import skins
from pack import write_3mf,partition,oriented
from build import HEAD_SEAM
import io
cam=ROOT/'optics'
cam.mkdir(exist_ok=True)
ax=np.array([27.6,-120.7,239.15])
sx,sz=np.tan(np.deg2rad([41,33]))
def rays(m,p):
    xg,yg=np.meshgrid(np.linspace(-1,1,65),np.linspace(-1,1,49))
    dirs=np.stack((xg.ravel()*sx,np.full(xg.size,-1.),yg.ravel()*sz),axis=1)
    cover=np.asarray([bool(m.ray_cast(p,p+55*q)) for q in dirs])
    return cover.reshape(xg.shape)
def reshape(shell):
    # Flared cutout from 1.8 mm behind nominal tip including a 0.9 mm radial reserve.
    o=ax+[0,1.8,0]
    tool=combine(*[block(o+[0,-d,0],(1.8+2*sx*d,.01,1.8+2*sz*d)) for d in [0,55]]).hull()
    return max((shell-tool).decompose(),key=lambda m:m.volume()).simplify(.006)
def run():
    cells=[]
    for mode in ('print','felt'):
        src=skins(mode)['head']
        opt=reshape(src)
        mount=solid(trimesh.load_mesh(ROOT/'shell'/'assembled'/(mode+'-head-mount.stl')))
        for kind,m in [('original',src),('flared',opt)]:
            for dy in (0,1,2):
                occluded=rays(m,ax+[0,dy,0])
                rec=[mode,kind,dy,occluded.size,int(occluded.sum()),round(100*(1-occluded.mean()),2),int(occluded[24,32]),round(mount.min_gap(m,2),4)]
                print(rec,flush=True);cells.append(rec)
                if kind=='flared':assert occluded.sum()==0
        face=opt.trim_by_plane((0,-1,0),-HEAD_SEAM)
        assert len(face.decompose())==1
        parts=partition(face,'01-face') if mode=='print' else {0:face}
        angle=-90.
        lo=np.array(face.rotate([angle,0,0]).bounding_box())
        shift=[-(lo[0]+lo[3])/2+128,-(lo[1]+lo[4])/2+128,-lo[2]]
        dest=cam/(mode+'-01-face-flared.3mf')
        meshes={k:to_tri(oriented(m,angle,shift)) for k,m in parts.items()}
        write_3mf(dest,meshes)
        print(dest.name,len(parts),'volume loss',round(src.volume()-opt.volume(),2))
    with (cam/'rays.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['cover','window','assumed_pupil_recess_mm','rays','blocked','unobstructed_percent','centre_blocked','mount_clearance_mm']);w.writerows(cells)
if __name__=='__main__':run()
