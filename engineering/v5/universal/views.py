"""Orthographic, depth-tested renderings and exact geometry cuts of R2/U1."""
from housing import *
from test_fit import shell
from revision.assembly import modules_for
from PIL import Image,ImageDraw
import sys
sys.path.insert(0,str(V5/'layout'))
from sections_bp import S, text, rect, label, pane, COL, WHITE, INK, SLATE, TEAL, RED, RULE, BACK
COL.update({'core':'#58718B','housing':'#087869','shoe':'#D88139','bolt':'#734C9A','nut':'#734C9A',
            'wall':'#A6B2BA','dark':'#344E67','metal':'#8194A9','eye':'#26699B'})
def rgb(c):return np.array(list(bytes.fromhex(c[1:])),float)

def render(objects,w,h,az=-27.,el=19.):
    # Orthographic camera overlooking the +X, -Y corner.
    az,el=np.deg2rad([az,el])
    eye=np.array([np.cos(az)*np.cos(el),np.sin(az)*np.cos(el),np.sin(el)])
    right=np.array([-np.sin(az),np.cos(az),0.])
    cam=np.array([right,-np.cross(eye,right),eye])
    tris=[]
    colors=[]
    for mesh,color in objects:
        tm=to_tri(mesh)
        normal=tm.face_normals@cam.T
        keep=normal[:,2]>1e-5
        tris.append(tm.triangles[keep]@cam.T)
        n=normal[keep]
        intensity=.69+.34*np.maximum(0.,n@[-.45,-.62,.64])+.05*n[:,2]
        colors.append((intensity[:,None]*rgb(COL[color])).clip(0,255))
    faces=np.concatenate(tris)
    palette=np.concatenate(colors)
    lo,hi=faces.min((0,1)),faces.max((0,1))
    faces-=(lo+hi)*.5
    faces*=min((w-44)/(hi[0]-lo[0]),(h-38)/(hi[1]-lo[1]))*S
    faces+=np.array([S*w/2,S*h/2,0.])
    depth=np.full((h*S,w*S),-np.inf)
    pixels=np.empty((h*S,w*S,3),dtype=np.uint8)
    pixels[:]=rgb(BACK)
    for tri,color in zip(faces,palette):
        a,b,c=tri
        u,v=b-a,c-a
        denom=u[0]*v[1]-u[1]*v[0]
        if abs(denom)<1e-7:continue
        x,y=np.ceil(tri.min(0)[:2]).astype(int)
        X,Y=np.floor(tri.max(0)[:2]).astype(int)
        if x>X or y>Y:continue
        xx=np.arange(x,X+1)[None,:]-a[0]
        yy=np.arange(y,Y+1)[:,None]-a[1]
        s=(xx*v[1]-yy*v[0])/denom
        r=(yy*u[0]-xx*u[1])/denom
        z=a[2]+s*u[2]+r*v[2]
        patch=depth[y:Y+1,x:X+1]
        good=(s>=-1.e-7)&(r>=-1.e-7)&(s+r<=1.0000001)&(z>patch)
        patch[good]=z[good]
        pixels[y:Y+1,x:X+1][good]=color
    return Image.fromarray(pixels)

def run():
    skins=shell(BASE)
    core=modules_for()
    kits={s.tag:g for s,g in objects(BASE)}
    im=Image.new('RGB',(S*1970,S*1540),WHITE)
    text(im,55,61,'U1   /   외장에 맞춰 바꾸는 세 가지 조립체',43,INK,True)
    text(im,1910,62,'R2    •    말티즈    •    mm',22,SLATE,True,'rm')
    for dx,k,l in [(55,'core','R2 기구'),(224,'housing','공통 하우징'),(444,'shoe','외장 맞춤부'),(655,'bolt','M2 가로 볼트와 너트'),(982,'wall','외피 단면')]:
        label(im,dx,125,k,l)
    rect(im,55,164,1855,1,RULE)
    specs=[('H','머리','30 × 4 가로대와 카메라 받침','head','H',-25.,-142.5,11.6,'XY   /   Z = 239'),
           ('C','몸통','B′ 트레이를 받치는 왼쪽과 오른쪽 네 곳','body','C-front-R',29.,-1.0,10.6,'XZ   /   Y = -7'),
           ('T','꼬리','Ø6 꼬리축 소켓과 연결봉','tail','T',30.,114.,14.2,'XY   /   Z = 73.6')]
    for i,(key,name,desc,module,location,x0,z0,scale,plane) in enumerate(specs):
        x=55+625*i
        text(im,x,215,key+'1     '+name,33,TEAL,True)
        text(im,x,260,desc,22,SLATE)
        group=core[key+'1']
        objs=[(p.m,{'joint':'metal','drive':'dark','board':'dark','optics':'eye'}.get(p.kind,'core')) for p in group.values()]
        objs.extend((m,k) for tag,d in kits.items() if tag[0]==key for k,m in d.items())
        image=render(objs,605,465,az=[-23.,-32.,-24.][i],el=[16.,22.,-18.][i])
        im.paste(image,(x*S,298*S))
        text(im,x,808,'가로 볼트를 지나는 단면',23,INK,True)
        text(im,x+601,808,plane,20,SLATE,True,'rm')
        layers=[(skins[module],'wall')]+[(p.m,'core') for p in group.values()]+[(m,k) for k,m in kits[location].items()]
        cut=-7.
        if key in ('H','T'):
            layers=[(m.rotate((90.,0.,0.)),c) for m,c in layers]
            cut=-239. if key=='H' else -73.6
        pane(im,x,845,605,570,layers,'Y',cut,x0,z0,scale,5)
        text(im,x,1454,['90° 꺾인 거치대에 카메라 삽입 공간을 남겼다.','오른쪽 앞 지지대의 밑면이 외피를 따라간다.','가로 볼트 아래로 꼬리축이 들어간다.'][i],21,SLATE)
    text(im,54,1510,'외장 쪽 혀 폭 6.0    /    하우징 홈 폭 6.4    /    편측 여유 0.20    /    관통 Ø2.3    /    조립체마다 축척이 다르다.',21,INK,True)
    im.resize((1970,1540),Image.Resampling.LANCZOS).save(HERE/'assembly.png')
if __name__=='__main__':run()
