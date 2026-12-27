"""Generate a static, anonymous dog mesh for testing automatic joint placement.

The shapes and markings are an original sculpt inspired by the example photos.
No embedded joint metadata or vertex groups. Run with NumPy from software/.
"""
import json
import struct
from pathlib import Path

import numpy as np


OUT = Path(__file__).resolve().parents[1] / 'examples' / 'Tricolor.glb'
NECK = (0., 1.98, .94)
TAIL = (0., 1.46, -1.19)
STEP = .034
ORIGIN = np.array([-1.5, -.19, -2.55])
AXES = [np.arange(a, b, STEP, dtype=np.float32) for a, b in zip(ORIGIN, [1.5, 3.7, 2.5])]
SHAPE = tuple(map(len, AXES))


def sculpt():
    """Smooth unions of volumes. The fluting follows the outer ears and plume."""
    field = np.full(SHAPE, 9., dtype=np.float32)

    def blob(pos, radii, blend=.08, *, tilt=0., spread=0., locks=False):
        s = np.array(radii)
        extent = s + blend*2 + STEP*2
        extent[0] += abs(spread)*s[1]
        extent[2] += abs(tilt)*s[1]
        ranges = tuple(slice(*np.searchsorted(a, [c-r, c+r]))
                       for a, c, r in zip(AXES, pos, extent))
        x,y,z = np.ix_(*(a[i]-c for a,i,c in zip(AXES,ranges,pos)))
        a = (x-spread*y)/s[0]
        b = y/s[1]
        c = (z-tilt*y)/s[2]
        rr = np.sqrt(a*a+b*b+c*c)
        # Approximate the signed distance using the gradient in the radial direction.
        grad = np.sqrt((a/s[0])**2 + (b/s[1])**2 + (c/s[2])**2)
        dist = (rr-1)*(rr+.01)/(grad+.01)
        if locks:
            wave = .7*np.sin(8*y+.9) + .53*np.cos(4*y)
            dist += (.024*np.cos(13*np.arctan2(c,a)+wave)
                     + .010*np.cos(23*np.arctan2(c,a)+wave*2))*np.minimum(1, a*a+c*c)
        base = field[ranges]
        influence = np.maximum(0., blend-np.abs(base-dist))
        base[:] = np.minimum(base, dist) - influence**2/(4*blend)

    # Barrel, tucked waist, shoulders, and ruff.
    blob((0,1.24,-.08),(.598,.60,1.18))
    blob((0,1.16,-.78),(.55,.56,.52),.21)
    blob((0,1.25,.56),(.666,.745,.63),.235)
    blob((0,1.76,.88),(.47,.59,.468),.135,tilt=.38)
    for side in (-1,1):
        s = float(side)
        # Forelegs and hindquarters.
        blob((.369*s,.715,.69),(.207,.55,.231),.18,spread=-.05*s)
        blob((.411*s,.408,.675),(.174,.33,.183),.095,tilt=-.13)
        blob((.371*s,1.015,-.72),(.31,.616,.386),.172,tilt=-.11)
        blob((.411*s,.697,-.781),(.226,.29,.303),.16,tilt=.48)
        blob((.415*s,.464,-.922),(.185,.297,.196),.13,tilt=-.07)
        # Padded paws and slightly separated toes.
        for z in (.75, -.829):
            x = .419*s
            blob((x,.168,z),(.231,.163,.272),.068)
            for toe in (-1,0,1):
                blob((x+toe*.139,.119,z+.162-.037*abs(toe)),
                     (.102,.117,.15),.032)
        blob((s*.217,1.355,1.093),(.163,.357,.16),.07,spread=s*.24,tilt=-.02)
    # Raised, feathered tail, tapered at both ends.
    curve = [
        (0.,1.46,-1.19,.147),(.027,1.50,-1.39,.153),
        (.062,1.59,-1.56,.168),(.12,1.72,-1.713,.184),
        (.174,1.90,-1.817,.189),(.208,2.07,-1.848,.211),
        (.224,2.248,-1.827,.214),(.223,2.414,-1.747,.195),
        (.202,2.54,-1.616,.155),(.159,2.602,-1.489,.102),
        (.091,2.583,-1.374,.056)]
    for x,y,z,r in curve:
        blob((x,y,z),(r*.87,r,r*1.15),.08)
    for s in (-1,1):
        blob((.19+s*.088,2.125,-1.77),(.105,.297,.196),.038,spread=-.085*s,tilt=.38)
    # Round skull and sculpted cheek pads.
    blob((0,2.583,1.17),(.818,.761,.751),.092)
    blob((0,2.306,1.41),(.666,.434,.49),.128)
    for s in (-1,1):
        blob((s*.172,2.345,1.859),(.268,.238,.245),.096)
        blob((s*.705,2.635,1.143),(.292,.524,.35),.131,spread=-s*.35,tilt=.063)
        blob((s*.883,2.27,1.065),(.313,.647,.427),.116,spread=-s*.24,tilt=.126,locks=True)
        blob((s*.918,1.965,1.02),(.296,.327,.392),.116,locks=True)
        blob((s*.867,1.889,.914),(.215,.327,.275),.07,spread=-s*.19)
    # Gentle wash of shorter waves on the coat, kept away from the face.
    x,y,z = np.ix_(*AXES)
    f = np.clip((1.69-z)*3.,0,1)*np.clip((y-.12)*4,0,1)
    field += f*(.003*np.sin(26*y+8*x)*np.cos(22*z-4*x)+.003*np.sin(27*x+15*z)*np.cos(9*y))
    return field


def surface(field):
    """Surface nets. One vertex per intersected voxel, one quad per crossing."""
    # Alternating signs at the four corners of a grid face make the same
    # dual edge belong to four triangles. Resolve the shallowest sample first.
    for d in range(3):
        a = np.moveaxis(field,d,2)
        b = a<0
        ambiguous = ((b[1:,1:]==b[:-1,:-1]) & (b[1:,:-1]==b[:-1,1:]) &
                     (b[1:,1:]!=b[1:,:-1]))
        for x,y,z in np.argwhere(ambiguous):
            tile = a[x:x+2,y:y+2,z]
            tile.flat[abs(tile).argmin()] *= -1
    slot = np.full(field.shape,-1,dtype=np.int32)
    points = np.zeros((*field.shape,4),dtype=np.float32)
    faces = []
    for d in range(3):
        front = field.take(np.arange(field.shape[d]-1),axis=d)
        back = field.take(np.arange(1,field.shape[d]),axis=d)
        edge = np.argwhere((front<0)!=(back<0))
        sign = front[tuple(edge.T)]<0
        offset = np.eye(3,dtype=np.int32)
        values = front[tuple(edge.T)]
        t = values/(values-back[tuple(edge.T)])
        intersections = edge + t[:,None]*offset[d]
        u,v = offset[(d+1)%3],offset[(d+2)%3]
        vertices = [edge,edge-u,edge-u-v,edge-v]
        for p in vertices:
            points[tuple(p.T)] += np.column_stack([intersections,np.ones(len(p))])
        faces.append((vertices,sign))
    active = points[...,3]>0
    slot[active] = np.arange(active.sum())
    points = points[active].astype(float)
    points = ORIGIN + points[:,:3]/points[:,3:]*STEP
    quads = []
    for vertices,sign in faces:
        q = np.column_stack([slot[tuple(p.T)] for p in vertices])
        q[~sign] = q[~sign,::-1]
        quads.append(q)
    q = np.vstack(quads)
    f = np.vstack([q[:,[0,1,2]],q[:,[0,2,3]]])
    return points,f


def paint(p):
    x,y,z = p.T
    ax = abs(x)
    def soft(v,span=.043):
        return np.clip(.5+v/span,0,1)[:,None]
    def coat(col,other,alpha):
        return col*(1-alpha)+other*alpha
    black = np.array([48,46,53])
    tan = np.array([195,118,57])
    white = np.array([255,248,227])
    jag = (.024*np.sin(18*z+13*x)*np.cos(y*17) + .009*np.cos(24*y-35*x))
    # The dark saddle follows the shoulder and tapers into the white bib.
    top = soft(y-1.06+.082*np.cos(z*4)-.13*z+.06*np.sin(z*6)+jag)
    edge = .29+.26*np.cos(x*4.)+.51*(y-1.25)+.08*np.sin(y*8.)
    blanket = top*soft(edge-z+jag)
    caramel = soft(1.-((y-.975)/.307)**2-((z+.925)/.489)**2 + 4*jag,.17)
    fur = coat(white,tan,caramel)
    fur = coat(fur,black,blanket)
    # Plume has a white tip and a black root.
    fur = coat(fur,coat(black,white,soft(y-1.855+x*.22+jag)),soft(-1.293-z))
    # Tricolour mask with a white blaze that widens at the crown and snout.
    crown = coat(tan,black,soft(y-2.415+ax*.09+jag))
    blaze = (.088+.27*np.clip(y-2.866,0,1)+.476*np.clip(2.731-y,0,.53))
    crown = coat(crown,white,soft(blaze-ax+jag*.47)*soft(z-1.084))
    crown = coat(crown,white,soft(z-1.728+jag*.55)*soft(2.53-y+jag*.44)*soft(.444-ax))
    brows = ((ax-.382)/.134)**2+((y-2.849+.27*(ax-.383))/.086)**2
    crown = coat(crown,tan,soft(1-brows,.58)*soft(z-1.557))
    crown = coat(crown,black,soft(1.17-z))
    fur = coat(fur,crown,soft(y-1.925+jag)*soft(z-.23))
    ears = soft(ax-.628+jag)*soft(y-1.53)*soft(z-.426)*soft(1.547-z)
    fur = coat(fur,black,ears)
    # Subtle wool-like variation and contact shade under the brow and body.
    light = .972+.024*np.cos(32*x+11*y)*np.sin(43*z+3*y)+.022*np.cos(13*y-21*z)
    light -= .112*soft(.5-y).ravel()*(1-y*2.)
    light -= .16*np.exp(-((y-1.92)/.175)**2)*(z>.63)
    return np.clip(fur*light[:,None],0,255)


def parts():
    verts,indices,colors = [],[],[]

    def mesh(p,f,rgb):
        indices.append(f+sum(map(len,verts)))
        verts.append(p)
        colors.append(np.broadcast_to(rgb,p.shape))

    p,f = surface(sculpt())
    mesh(p,f,paint(p))

    def bead(pos,radii,rgb,turn=0.,tilt=0.,count=18):
        """UV sphere with shared poles. Axes are local to the detail."""
        n=count
        a = np.arange(n)*2*np.pi/n
        b = np.arange(1,n//2)[:,None]*2*np.pi/n
        rings = np.stack([np.sin(b)*np.sin(a), np.cos(b)+a*0, np.sin(b)*np.cos(a)],-1)
        p = np.vstack([[0,1,0],rings.reshape(-1,3),[0,-1,0]])*radii
        cos,sin = np.cos,np.sin
        p = p @ np.array([[1,0,0],[0,cos(tilt),sin(tilt)],[0,-sin(tilt),cos(tilt)]])
        p = p @ np.array([[cos(turn),0,-sin(turn)],[0,1,0],[sin(turn),0,cos(turn)]])
        t = np.arange(n)
        q = t + 1
        q2 = (t+1)%n + 1
        v = len(p)-1
        f = [np.column_stack([0*t,q,q2]),np.column_stack([0*t+v,v-q,v-q2])]
        for i in range(n//2-2):
            f.extend([np.column_stack([q,q+n,q2]),np.column_stack([q2,q+n,q2+n])])
            q+=n
            q2+=n
        mesh(p+pos,np.vstack(f),rgb)

    for s in (-1,1):
        bead((s*.366,2.581,1.825),(.157,.173,.096),[23,18,21],turn=s*.42,count=26)
        bead((s*.375,2.576,1.845),(.132,.144,.103),[104,61,34],turn=s*.42,count=24)
        bead((s*.38,2.598,1.864),(.12,.121,.102),[19,16,22],turn=s*.42,count=24)
        bead((s*.423-.029,2.65,1.949+s*.01),(.045,.046,.023),[255,255,253],turn=s*.42,count=14)
        bead((s*.431+.029,2.553,1.941-s*.011),(.016,.017,.011),[255,249,242],count=12)
    bead((0,2.47,2.065),(.181,.125,.12),[38,31,35],count=26)
    bead((0,2.427,2.076),(.118,.102,.108),[38,31,35],count=18)
    bead((-.039,2.516,2.174),(.052,.014,.007),[120,109,102],count=14)
    for s in (-1,1):
        bead((s*.089,2.453,2.163),(.039,.025,.019),[19,14,17],count=14)
    bead((0,2.166,1.9),(.264,.142,.131),[60,34,32],count=26)
    bead((0,2.087,1.97),(.151,.153,.104),[245,128,135],tilt=-.48,count=24)
    bead((0,2.089,2.074),(.008,.06,.014),[206,86,95],tilt=-.48,count=12)
    bead((0,1.865,.927),(.561,.118,.592),[49,102,79],tilt=.098,count=38)
    bead((0,1.748,1.491),(.036,.092,.036),[219,160,68],count=14)
    bead((0,1.625,1.488),(.112,.124,.04),[226,160,67],count=22)
    bead((0,1.625,1.521),(.087,.096,.022),[255,204,96],count=18)

    p,f,c = np.vstack(verts),np.vstack(indices),np.vstack(colors)
    # Shared geometric normals for the merged primitive.
    a,b,d = p[f].transpose((1,0,2))
    normals = np.cross(b-a,d-a)
    n = np.zeros_like(p)
    for i in range(3):
        np.add.at(n,f[:,i],normals)
    n /= np.linalg.norm(n,axis=1,keepdims=True)
    assert np.isfinite(n).all()
    return p,n,c,f


def generate():
    points,normals,colors,faces = parts()
    assert len(points)<65536
    edges = np.vstack([faces[:,[i,(i+1)%3]] for i in range(3)])
    _,counts = np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    assert np.all(counts==2)
    lo,hi = points.min(0),points.max(0)
    def pivot(v):
        return ((v-lo)/(hi-lo)).round(4).tolist()
    print(len(points),'vertices',len(faces),'triangles. Neck',pivot(NECK),'tail',pivot(TAIL))
    # Export in metres with the paws resting on the ground.
    pos = (.1*(points-[0,lo[1],0])).astype('<f4')
    rgb = colors/255
    linear = np.where(rgb<.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    rgba = np.column_stack([linear,np.ones(len(linear))])
    arrays = [pos,normals.astype('<f4'),np.rint(rgba*65535).astype('<u2'),faces.astype('<u2')]
    views,accessors,blob = [],[],bytearray()
    fields = [('VEC3',5126),('VEC3',5126),('VEC4',5123),('SCALAR',5123)]
    for i,(a,(kind,code)) in enumerate(zip(arrays,fields)):
        views.append(dict(buffer=0,byteOffset=len(blob),byteLength=a.nbytes,target=34963 if i==3 else 34962))
        accessors.append(dict(bufferView=i,componentType=code,
                              count=a.size if i==3 else len(a),type=kind))
        blob.extend(a.tobytes())
        blob.extend(b'\0'*(-len(blob)%4))
    accessors[2]['normalized'] = True
    accessors[0].update(min=pos.min(0).tolist(),max=pos.max(0).tolist())
    model = dict(asset={'version':'2.0'},scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0)],
                 buffers=[dict(byteLength=len(blob))],bufferViews=views,accessors=accessors,
                 materials=[dict(pbrMetallicRoughness=dict(metallicFactor=0,roughnessFactor=.84))],
                 meshes=[dict(primitives=[dict(attributes={'POSITION':0,'NORMAL':1,'COLOR_0':2},
                                               indices=3,material=0)])])
    meta = json.dumps(model,separators=(',',':')).encode()
    meta += b' '*(-len(meta)%4)
    return (struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(blob),len(meta),b'JSON')
            +meta+struct.pack('<I4s',len(blob),b'BIN\0')+blob)


if __name__=='__main__':
    OUT.write_bytes(generate())
    print(OUT.name, OUT.stat().st_size, 'bytes')
