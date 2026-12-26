"""Technical sections. Draw the cut contours of manifold solids, with the nominal silhouette in grey."""
from inspect_model import *
from interfaces import merged
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import os
from geometry import source
OUT=ROOT/'outputs'
S=2; W,H=2020,1580
ink='#132D3E';small='#536C7C';light='#CFDBE1';paper='#FFFFFF';accent='#13695F'
colors={'frame':'#455C76','board':'#168578','battery':'#E3A344','drive':'#D76350','joint':'#9266B8','wiring':'#758799','optics':'#344452','electronics':'#3C86C4','shell':'#9B7846','mount':'#B0A1C6'}
@lru_cache(None)
def font(px,bold):
    return ImageFont.truetype(os.environ.get('V5_KOREAN_FONT','/System/Library/Fonts/AppleSDGothicNeo.ttc'),int(S*px),index=(0 if 'V5_KOREAN_FONT' in os.environ else bold))
def label(x,y,t,sz=26,col=ink,bold=2,a='lm'):
    dr.text((round(x*S),round(y*S)),t,col,font(sz,bold),anchor=a)
def line(points,w=1,col=light):
    dr.line([(round(x*S),round(y*S)) for x,y in points],fill=col,width=round(w*S),joint='curve')
def rect(x,y,r,b,c):
    dr.rectangle([int(z*S) for z in (x,y,r,b)],fill=c)
def style(x,y,t,c):
    rect(x,y-10,x+20,y+10,c);label(x+30,y+1,t,24,ink,4)
def cut(m,axis,value):
    mat=[[[0,1,0,0],[0,0,1,0],[1,0,0,0]],[[1,0,0,0],[0,0,1,0],[0,-1,0,0]],np.eye(3,4).tolist()][axis]
    return m.transform(np.array(mat,dtype=float)).slice(-value if axis==1 else value).to_polygons()
def draw_panel(v,x,axis,value,mode):
    ps=merged(v)
    meta={'A':('하부 배터리 · 양측 지지대',111,132,11.734),'B':('상부 배터리 · 중앙 지지대',113,136,10.734)}
    name,w,h,c=meta[v]
    label(x,213,v,45,accent,6)
    label(x+60,213,name,34,ink,6)
    label(x,263,f'고정체  {w} × 168 × {h} mm      /      보드 위 간격  {c:.2f} mm',25,small,2)
    y0=1292
    sc=[3.15,3.75,3.13][axis]
    u0=x+[496,452,453][axis]
    z0=y0 if axis<2 else 768
    def p(u,z):return u0+u*sc,z0-z*sc
    xlo,xhi,zlo,zhi=[(-150,128,0,305),(-110,110,0,246),(-116,116,-130,153)][axis]
    for u in range(-150,151,25):
        if xlo<=u<=xhi:
            line([p(u,zlo),p(u,zhi)],1.4 if u==0 else 1,'#BDCED4' if u==0 else '#EBF0F3')
            if u%50==0:label(p(u,0)[0],p(u,zlo)[1]+28,str(u).replace('-','-'),19,small,2,'mm')
    for z in range(-150,326,25):
        if zlo<=z<=zhi:
            line([p(xlo,z),p(xhi,z)],1,'#E1E8EC')
            if z%50==0:label(p(xlo,z)[0]-13,p(0,z)[1],str(z).replace('-','-'),19,small,2,'rm')
    def object2d(m,col,outline=False):
        contours=cut(m,axis,value)
        if len(contours)==0:return
        coords=[]
        for q in contours:
            if len(q)<3:continue
            area=sum(q[:,0]*np.roll(q[:,1],-1)-q[:,1]*np.roll(q[:,0],-1))
            coords.append((area,[(round(u*S),round(z*S)) for u,z in [p(*pair) for pair in q]]))
        if not coords:return
        if outline:
            for a,pts in coords:
                dr.line(pts+[pts[0]],col,S*2,joint='curve')
            return
        pts=[pt for area,poly in coords for pt in poly]
        left=min(t[0] for t in pts)-1;top=min(t[1] for t in pts)-1
        mask=Image.new('L',(max(t[0] for t in pts)-left+2,max(t[1] for t in pts)-top+2))
        brush=ImageDraw.Draw(mask)
        for area,poly in sorted(coords,key=lambda k:-abs(k[0])):
            brush.polygon([(a-left,b-top) for a,b in poly],255 if area>0 else 0)
        img.paste(col,(left,top,left+mask.width,top+mask.height),mask)
        for a,pts in coords:dr.line(pts+[pts[0]],'#294253' if col!=colors['shell'] else '#83643E',S,joint='curve')
    for m in original.values():object2d(m,'#CAD4D6',True)
    for s in surfaces.values():object2d(s,colors['shell'])
    for m in mounts.values():object2d(m,colors['mount'])
    object2d(solid(trimesh.load_mesh(ROOT/'shell'/'assembled'/f'{v}-{mode}-pads.stl')),colors['mount'])
    for a in ps.values():object2d(a.m,colors[a.kind])
    for key,t,sz in [('Orin_Nano_P3766','Jetson',24),('RRC2054','RRC2054',23),('PDB_allowance','PCB',19),('PMM20_allowance','PMM',18),('XL330_Yaw','Yaw',19),('XL330_Tail','Tail',16)]:
        a=ps[key];lo=np.array(a.m.bounding_box()[:3]);hi=np.array(a.m.bounding_box()[3:])
        if not lo[axis]<value<hi[axis]:continue
        xx,yy=p(*np.delete((lo+hi)/2,axis));label(xx,yy+1,t,sz,ink if key=='RRC2054' else paper,6,'mm')
    if axis==0:
        xx,yy=p(-62,189)
        for delta in ((-13,0,13,0),(0,-13,0,13)):line([(xx+delta[0],yy+delta[1]),(xx+delta[2],yy+delta[3])],3,paper)
        line([(xx+5,yy-5),(xx+149,yy-150),(x+623,yy-150)],2,ink)
        label(x+635,yy-154,'목 피벗',25,ink,6)
        label(x+635,yy-120,'(0, -62, 189)',22,small)
        label(x+24,1363,'앞쪽  -Y',22,small,4)
        label(x+899,1363,'뒤쪽  +Y',22,small,4,'rm')
    else:
        label(x+455,1363,'가로축 X  (mm)',22,small,4,'mm')
    line([(x+339,1355),(x+339,1367),(x+339+25*sc,1367),(x+339+25*sc,1355)],2,ink) if axis==0 else None
    if axis==0:label(x+431,1362,'25 mm',19,small)
def page(name,mode,axis,value,title,sub):
    global img,dr,original,surfaces,mounts
    img=Image.new('RGB',(W*S,H*S),paper)
    dr=ImageDraw.Draw(img)
    label(72,65,title,51,ink,6)
    label(1948,65,'MALTESE    /    V5 M1      •      mm',28,accent,6,'rm')
    label(74,128,sub,26,small)
    line([(72,166),(1948,166)],2,ink)
    line([(1009,195),(1009,1375)],2,light)
    original={k:source(k) for k in ['body','head','tail','earL','earR','nose','eye','glass']}
    surfaces=skins(mode)
    mounts={k:solid(trimesh.load_mesh(ROOT/'shell'/'assembled'/f'{mode}-{k}-mount.stl')) for k in ('head','tail')}
    for v,x in zip('AB',(73,1050)):draw_panel(v,x,axis,value,mode)
    line([(72,1400),(1948,1400)],2,light)
    for x,k,t in [(74,'frame','구조물'),(284,'board','Jetson'),(485,'battery','배터리'),(692,'drive','서보'),(867,'electronics','전원부'),(1080,'joint','회전부'),(1294,'shell','경질 외피' if mode=='print' else '펠트 라이너'),(1557,'mount','어댑터'),(1761,'outline','V3 윤곽')]:
        style(x,1454,t,colors.get(k,'#CAD4D6'))
    label(74,1521,'중립 자세에서 절단면이 지나는 재료만 표시했다. 고정체 치수는 배선과 가동부를 뺀 X × Y × Z 기준이다.',25,small)
    img.resize((W,H),Image.Resampling.LANCZOS).save(OUT/(name+'.png'))
if __name__=='__main__':
    page('sections','print',0,3.5,'말티즈 내부 프레임  /  세로 단면','X = 3.5 mm     ·     멀티컬러 외피     ·     피벗 표식은 절단면에 투영했다. 두 안의 축척은 같다.')
    page('sections-felt','felt',1,8.5,'펠트 라이너와 지지대  /  가로 단면','Y = 8.5 mm     ·     라이너 바깥의 2.5 mm는 펠트용 공간이다. 실제 양모의 두께와 눌림은 포함하지 않았다.')
    page('sections-tail','print',0,41.5,'꼬리 구동부와 장착대  /  세로 단면','X = 41.5 mm     ·     멀티컬러 외피     ·     서보 축 옆을 지나는 단면이다. 목 피벗은 절단면에 투영했다.')
    page('sections-fork','print',0,22.25,'목 지지대와 배터리 받침  /  세로 단면','X = 22.25 mm     ·     멀티컬러 외피     ·     목 포크와 하부 지지대를 통과한다. 목 피벗은 절단면에 투영했다.')
    page('sections-pads','print',1,38.5,'몸통 안쪽의 받침 위치  /  가로 단면','Y = 38.5 mm     ·     멀티컬러 외피     ·     연보라색 받침이 양쪽 레일 아래에 놓인다. 고정용 접착층은 생략했다.')
    page('sections-ports','print',0,13.0,'모듈 분리면  /  목과 꼬리 체결부','X = 13 mm     ·     머리의 오른쪽 고정 핀과 꼬리 플랜지 가장자리를 통과한다. 목 피벗은 절단면에 투영했다.')
