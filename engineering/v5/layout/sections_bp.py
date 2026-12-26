"""Registered CAD sections through the battery, central support and underside contacts."""
from functools import lru_cache
import os
from PIL import Image,ImageDraw,ImageFont,ImageChops
from check_bp import HERE, merged, shell_parts, box, BAT_Y, BATT_W, BATT_D

S=2
WHITE='#FFFFFF'
INK='#182F45'
TEAL='#126D63'
LIME='#D0EDDA'
SLATE='#4C6479'
RED='#C43A25'
BACK='#F3F7F8'
RULE='#DAE4E9'
COL={'frame':'#445C73','board':'#176F66','battery':'#EDB04D','electronics':'#386EAE',
     'drive':'#9B6A9E','joint':'#70849A','optics':'#766299','wiring':'#7B8B9A',
     'pad':'#A1633B','new':'#82499F','skin':'#718F9D','issue':RED,'test':'#F4DA99'}
@lru_cache(None)
def font(size,bold):
    path=os.getenv('V5_KOREAN_FONT','/System/Library/Fonts/AppleSDGothicNeo.ttc')
    return ImageFont.truetype(path,S*size,index=0 if os.getenv('V5_KOREAN_FONT') else (6 if bold else 2))
def rect(img,x,y,w,h,c):
    ImageDraw.Draw(img).rectangle((round(S*x),round(S*y),round(S*(x+w)),round(S*(y+h))),fill=c)
def text(img,x,y,s,px=23,color=INK,bold=False,anchor='lm'):
    ImageDraw.Draw(img).text((round(S*x),round(S*y)),s,fill=color,font=font(px,bold),anchor=anchor)
def label(img,x,y,tag,s):
    rect(img,x,y-9,19,19,COL[tag])
    text(img,x+28,y,s,22,INK,True)
def render(im,path):
    im.resize((im.width//S,im.height//S),Image.Resampling.LANCZOS).save(HERE/path)

def pane(im,x,y,w,h,objects,plane,value,u0,z0,scale,grid=10,fan=None,labels=()):
    panel=Image.new('RGB',(w*S,h*S),BACK)
    def pt(u,z):
        return ((u-u0)*scale,h-(z-z0)*scale)
    def xy(u,z):return tuple(round(s*S) for s in pt(u,z))
    dr=ImageDraw.Draw(panel)
    if fan:
        left,bottom=xy(fan[0],fan[1])
        right,top=xy(fan[2],fan[3])
        dr.rectangle((left,top,right,bottom),fill=LIME)
    for u in range(-160,221,grid):
        dr.line([xy(u,-20),xy(u,260)],fill=RULE,width=S)
        dr.line([xy(-200,u),xy(200,u)],fill=RULE,width=S)
    for m,color in objects:
        if plane=='X':
            shape=m.transform(((0.,1.,0.,0.),(0.,0.,1.,0.),(1.,0.,0.,0.))).slice(value)
        else:
            shape=m.rotate((-90.,0.,0.)).slice(-value)
        mask=Image.new('1',panel.size,0)
        for pts in shape.to_polygons():
            if len(pts)<3:continue
            poly=Image.new('1',panel.size,0)
            ImageDraw.Draw(poly).polygon([xy(a,b) for a,b in pts],fill=1)
            mask=ImageChops.logical_xor(mask,poly)
        panel.paste(COL[color],(0,0,*panel.size),mask)
    for a,b,l,px,c in labels:
        text(panel,*pt(a,b),l,px,c,True,'mm')
    im.paste(panel,(x*S,y*S))

def scene(v,skins):
    objs=merged('THIN16' if v=='direct' else v)
    if v=='direct':
        for n in ('Envelope_16mm','Pack_basket','L_pack_riser','R_pack_riser'):
            del objs[n]
    planes=[(skins['body'],'skin')]
    for n,p in objs.items():
        category=p.kind
        if 'pad_spacer' in n or 'Spine_shim' in n:
            category='new'
        elif n=='Envelope_16mm':
            category='test'
        planes.append((p.m,category))
    planes.append((skins['pads'],'pad'))
    if v=='direct':
        batt=box(0,BAT_Y,19.5,BATT_W,BATT_D,23.).m
        planes.extend(((batt,'battery'),(batt^skins['body'],'issue')))
    return planes

def compare(skins):
    img=Image.new('RGB',(2020*S,1470*S),WHITE)
    text(img,55,67,'배터리를 아래로 옮긴 B형의 세 가지 배치',43,INK,True)
    text(img,56,120,'왼쪽이 앞쪽, 오른쪽이 꼬리 쪽이다. 위는 중앙 X = 0 mm, 아래는 배터리 모서리 X = 38.75 mm의 단면이다.',24,SLATE)
    for dx,kind,word in [(55,'skin','펠트 라이너'),(251,'frame','프레임'),(398,'board','Jetson'),(542,'battery','배터리'),(686,'electronics','전원부'),(835,'new','높이 보강재'),(1030,'issue','간섭'),(1150,'drive','서보')]:
        label(img,dx,172,kind,word)
    rect(img,1280,162,21,21,LIME)
    text(img,1311,172,'팬 상부 확보 영역',22,INK,True)
    rect(img,54,210,1912,1,RULE)
    for idx,v in enumerate(('direct','THIN16','BP')):
        x=54+idx*645
        header=['01   직접 맞교환','02   16 mm 공간 시험','03   B형 보정안 (BP)'][idx]
        sub=['기존 보드 높이와 23 mm 팩','기존 보드 높이와 가상 얇은 팩','보드를 7 mm 높이고 RRC2054 적용'][idx]
        text(img,x,259,header,32,RED if idx==0 else (TEAL if idx==2 else INK),True)
        text(img,x,301,sub,23,SLATE)
        layers=scene(v,skins)
        z=53.5 if idx==2 else 46.5
        top=z+34.766
        battery_center=[31.,33.,36.5][idx]
        labels=[(17.5,z+17.4,'Jetson',22,WHITE),
                (39,battery_center, '16 mm' if idx==1 else 'RRC2054',20,INK),
                (-12,116,'PMM',16,WHITE),(-16,137,'PDB',17,WHITE),
                (34,top+16,'팬 여유',19,TEAL)]
        pane(img,x,337,621,565,layers,'X',0.,-82.,-4.,3.35,10,(7.,top,61.,120.),labels)
        text(img,x+4,936,f'Jetson 밑면 Z = {z:.1f} mm',23,INK,True)
        text(img,x+617,936,['팩 바닥 19.5 mm','팩 바닥 25.0 mm','팩 바닥 25.0 mm'][idx],22,SLATE,False,'rm')
        pane(img,x,971,621,245,layers,'X',38.75,-13.,12.,13.5,5)
        title=['라이너와 372.72 mm³ 교차','라이너와 최소 2.72 mm','라이너와 최소 2.72 mm'][idx]
        text(img,x+2,1258,title,27,RED if idx==0 else TEAL,True)
        lines=[['배터리만 Z = 25 mm까지 올리면','트레이와 3,992.88 mm³ 겹친다.'],
               ['배터리 위쪽으로 1.50 mm가 남는다.','호환되는 실제 배터리는 선정하지 않았다.'],
               ['배터리 위쪽으로 1.50 mm가 남는다.','중앙 지지대와 목·꼬리 위치는 그대로다.']][idx]
        for i,msg in enumerate(lines):
            text(img,x+2,1304+36*i,msg,23,SLATE)
    rect(img,55,1386,1910,1,RULE)
    text(img,56,1428,'치수는 mm 단위다. 격자는 위 10 mm, 아래 5 mm다. 최소 간격과 교차 체적은 전체 3차원 형상에서 계산했다.',22,SLATE)
    render(img,'comparison.png')

def support(skins):
    im=Image.new('RGB',(1800*S,1090*S),WHITE)
    text(im,50,61,'B형 보정안의 지지대와 팬 공간',42,INK,True)
    text(im,51,111,'앞에서 본 가로 단면  ·  좌우 패드와 기존 몸통을 유지하고 보드 받침을 7 mm 높였다.',24,SLATE)
    for x,k,s in [(50,'frame','프레임'),(211,'pad','기존 B 패드'),(413,'new','7 mm 보강재'),(637,'battery','RRC2054'),(827,'skin','라이너')]:
        label(im,x,166,k,s)
    rect(im,50,207,1700,1,RULE)
    layers=scene('BP',skins)
    for i,(plane,caption,sub) in enumerate([(-7.,'앞쪽 Y = -7 mm','기존 패드 위의 보강재는 트레이와 맞닿는다.'),(38.5,'뒤쪽 Y = 38.5 mm','배터리와 옆 가이드 사이에는 한쪽당 0.675 mm가 남는다.')]):
        x=50+i*867
        text(im,x+2,248,caption,28,INK,True)
        focus=[(0,70.9,'Jetson',24,WHITE)]
        if i:focus.extend([(0,36.5,'RRC2054',24,INK),(0,101,'팬 위 개방 영역',22,TEAL)])
        pane(im,x,292,830,602,layers,'Y',plane,-76.,-3.,5.46,10,(-50.,88.266,50.,115.) if i else None,focus)
        text(im,x+2,935,sub,23,SLATE)
    rect(im,50,980,1700,1,RULE)
    text(im,50,1029,'하부 패드 위 0.35 mm는 탄성 시트용이다. 연두색은 팬 위에 남긴 공간이며, 실측 온도와 유량은 추가 검증이 필요하다.',23,SLATE)
    render(im,'supports.png')

if __name__=='__main__':
    skin=shell_parts('B','felt')
    compare(skin)
    support(skin)
