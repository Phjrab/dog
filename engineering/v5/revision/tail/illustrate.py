"""Generate a Korean orthographic view directly from the T1 linkage solids."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
import sys
import numpy as np
from upgrade import V5, INPUT, OUTPUT, THROW, translation, upgrade
import eco
sys.path.insert(0,str(V5/'layout'))
from sections_bp import S, text, rect, WHITE, INK, SLATE, TEAL, RULE, BACK
HERE=Path(__file__).resolve().parent
CRANK='#B95A22'
PIN='#4C337D'
ROD='#057669'
STEEL='#AABFCC'
DARK='#48657F'
PALE='#E5ECF1'
ANGLE=(-18.,0.,18.)
MOVING=[('T1_crank',CRANK),('Tail_spindle',CRANK),('T1_hub_screw',DARK),
        ('T1_rod',ROD),('T1_drive_pin',PIN),('T1_follower_pin',PIN)]
FIXED=[('T1_flange',STEEL),('T1_sleeve',DARK),('MG92B_tail',DARK)]
FIXED += [('T1_tab_'+k+'_'+str(i),INK) for k in ('nut','bolt') for i in (1,2)]

def pins(t):
    return [(v+translation(t))[:2]-[THROW,0] for v in (INPUT,OUTPUT)]

def point(p):
    return tuple(int(round(S*a)) for a in p)
def line(img,points,color,width=2):
    ImageDraw.Draw(img).line([point(p) for p in points],fill=color,width=S*width)
def dot(img,p,r,color):
    x,y=p
    ImageDraw.Draw(img).ellipse((*point((x-r,y-r)),*point((x+r,y+r))),fill=color)

def projected(img,shape,xy,color,side=False):
    if side:
        shape=shape.transform(((0.,1.,0.,0.),(0.,0.,1.,0.),(1.,0.,0.,0.)))
    mask=Image.new('1',img.size)
    for poly in shape.project().to_polygons():
        if len(poly)<3:continue
        single=Image.new('1',img.size)
        ImageDraw.Draw(single).polygon([point(xy(*p)) for p in poly],fill=1)
        mask=ImageChops.logical_xor(mask,single)
    img.paste(color,(0,0,*img.size),mask)

def side_view(main,ps):
    img=Image.new('RGB',(S*1000,S*463),BACK)
    def xy(y,z):return ((y-53.)*10.5,448-(z-48.)*10.5)
    for y in range(55,150,5):
        line(img,[xy(y,45),xy(y,95)],PALE,1)
    for z in range(50,95,5):
        line(img,[xy(52,z),xy(150,z)],PALE,1)
    for k,c in MOVING[::-1]+FIXED+[('T1_clip',PIN)]:
        projected(img,ps[k].m,xy,c,True)
    for (y,z),end,label in [((81.,82.),(389,79),'MG92B 서보'),((105.,60.),(548,212),'고정 지지대'),
                             ((124.,69.),(754,139),'꼬리축')]:
        x1,y1=xy(y,z)
        x2,y2=end
        line(img,[(x1,y1),(x2,y2)],INK,2)
        dot(img,(x1,y1),4,INK)
        text(img,x2+9,y2,label,21,INK,True)
    text(img,500,357,'회전축 아래로 지나가는 연결봉',20,TEAL,True,'mm')
    text(img,20,24,'+Z ↑',18,SLATE,True)
    text(img,974,432,'+Y →',18,SLATE,True,'rm')
    main.paste(img,point((52,218)))

def bottom(main,ps,t,index):
    x0=52+index*610
    img=Image.new('RGB',(S*586,S*295),BACK)
    def xy(x,y):return ((y-66.)*8.6,273.-(x-31.)*8.6)
    for n in range(70,136,5):
        line(img,[xy(28,n),xy(64,n)],PALE,1)
    for n in range(35,65,5):
        line(img,[xy(n,65),xy(n,135)],PALE,1)
    for k,c in FIXED:
        projected(img,ps[k].m,xy,'#DDE7ED' if k=='T1_flange' else '#C5D6DF')
    for p in pins(0):
        x,y=xy(*p)
        for dy in range(5,295,12):
            line(img,[(x,dy),(x,dy+6)],'#76869B',1)
    for k,c in MOVING:
        projected(img,ps[k].posed(t=t),xy,c)
    for n,q in enumerate((INPUT,OUTPUT)):
        axis=xy(*q[:2]);tip=xy(*pins(t)[n])
        line(img,[axis,tip],WHITE,2)
        dot(img,axis,9,INK);dot(img,axis,4,WHITE)
        dot(img,tip,5,WHITE)
        text(img,tip[0],tip[1]+30,'A' if n==0 else 'B',20,PIN,True,'mm')
    text(img,14,22,'+X ↑',16,SLATE,True)
    text(img,571,272,'+Y →',16,SLATE,True,'rm')
    main.paste(img,point((x0,840)))
    title=['-18°     두 핀이 꼬리 쪽으로','0°     중립','+18°     두 핀이 몸통 쪽으로'][index]
    text(main,x0,801,title,27,TEAL if index==1 else INK,True)
    dx,dy=translation(t)[:2]
    def signed(v): return f'{v:+.4f}' if abs(v)>.00001 else '0.0000'
    text(main,x0+3,1170,f'중립 기준 핀 변위     X {signed(dx)}     Y {signed(dy)}',20,SLATE)

def run():
    ps=upgrade(eco.merged('BP'))
    im=Image.new('RGB',(S*1910,S*1250),WHITE)
    text(im,52,57,'꼬리가 움직이는 원리',43,INK,True)
    text(im,488,60,'길이가 같은 두 크랭크가 평행하게 회전하고 연결봉은 기울기 변화 없이 이동한다.',26,SLATE)
    for i,(c,k) in enumerate([(DARK,'서보'),(STEEL,'지지대'),(CRANK,'크랭크와 꼬리축'),(ROD,'연결봉'),(PIN,'회전 핀'),(INK,'고정 축 중심')]):
        dx=(52,180,326,589,739,891)[i]
        rect(im,dx,105,19,19,c)
        text(im,dx+30,115,k,21,INK,True)
    text(im,1858,114,'T1     /     조립 좌표 기준     /     mm',20,SLATE,True,'rm')
    rect(im,52,148,1806,1,RULE)
    text(im,52,184,'옆에서 본 중립 위치',26,INK,True)
    text(im,1052,184,'왼쪽이 몸통, 오른쪽이 꼬리',21,SLATE,False,'rm')
    side_view(im,ps)
    left=1100
    text(im,left,184,'두 크랭크의 회전 반경과 핀 간격',26,INK,True)
    dist=np.linalg.norm(OUTPUT-INPUT)
    text(im,left,258,f'{THROW:.2f} mm',40,CRANK,True)
    text(im,left+352,258,f'{dist:.4f} mm',40,TEAL,True)
    text(im,left,304,'고정 축에서 각 핀까지',21,SLATE)
    text(im,left+352,304,'두 핀 중심 사이의 거리',21,SLATE)
    rect(im,left,340,757,1,RULE)
    text(im,left,382,'각도',21,SLATE,True)
    text(im,left+122,382,'입력 핀 A  (X, Y)',21,PIN,True)
    text(im,left+443,382,'출력 핀 B  (X, Y)',21,PIN,True)
    for i,t in enumerate(ANGLE):
        a,b=pins(t)
        y=438+i*58
        if i==1:rect(im,left-8,y-25,766,51,'#E8F5F2')
        text(im,left,y,['-18°','0°','+18°'][i],23,INK,True)
        for pad,q in zip((122,443),(a,b)):
            text(im,left+pad,y,f'({q[0]:.4f}, {q[1]:.4f})',23,INK,i==1)
    rect(im,left,592,757,1,RULE)
    text(im,left,628,'입력축  (42, 76)          꼬리축  (52, 124)',22,INK,True)
    text(im,left,668,'두 축은 고정되고, 핀 A와 B의 이동량은 같다.',21,SLATE)
    rect(im,52,710,1806,1,RULE)
    text(im,52,750,'아래에서 본 세 자세',26,INK,True)
    text(im,1858,750,'점선은 중립 핀의 Y 위치다. 같은 축척에서 비교한다.',21,SLATE,False,'rm')
    for i,t in enumerate(ANGLE):bottom(im,ps,t,i)
    text(im,52,1220,'공칭 강체 모형의 투영도다. 핀 유격과 실제 하중에 따른 변형은 반영하지 않았다.',18,SLATE)
    im.resize((1910,1250),Image.Resampling.LANCZOS).save(HERE/'mechanism.png')
if __name__=='__main__':
    run()
