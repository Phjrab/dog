"""Draw an actual XZ section comparison of a mismatched shoe and the refit."""
import os
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageChops
from compare import R, OLD, NEW, read_skin, read_mesh
from regenerate import merged

S=2
canvas=Image.new('RGB',(1540*S,1080*S),'white')
draw=ImageDraw.Draw(canvas)
INK='#162F43'
MID='#516A7A'
ACCENT='#0C7563'
PLASTIC='#B17234'
DANGER='#CE3724'
SHELL='#46748B'
CORE='#223E53'

@lru_cache(None)
def font(sz,bold):
    path=os.getenv('V5_KOREAN_FONT','/System/Library/Fonts/AppleSDGothicNeo.ttc')
    return ImageFont.truetype(path,S*sz,index=0 if os.getenv('V5_KOREAN_FONT') else (6 if bold else 2))

def text(x,y,s,sz=24,c=INK,bold=False):
    draw.text((x*S,y*S),s,fill=c,anchor='lm',font=font(sz,bold))

def cut(x,y,objects,w,h,scale,xc,zc):
    im=Image.new('RGB',(w*S,h*S),'#F4F7F8')
    def pt(u,v):
        return round((w/2+scale*(u-xc))*S),round((h/2-scale*(v-zc))*S)
    for m,c in objects:
        mask=Image.new('1',im.size,0)
        for points in m.rotate((-90,0,0)).slice(7.).to_polygons():
            poly=Image.new('1',im.size,0)
            ImageDraw.Draw(poly).polygon([pt(a,b) for a,b in points],fill=1)
            mask=ImageChops.logical_xor(mask,poly)
        im.paste(c,(0,0,*im.size),mask)
    canvas.paste(im,(x*S,y*S))

def main():
    text(55,57,'몸통 폭이 달라질 때 바뀌는 부분',43,INK,True)
    text(55,108,'A 프레임 앞쪽 오른발  ·  Y = -7 mm 가로 단면  ·  둘째 줄은 바닥 접촉부 확대',23,MID)
    for x,word,color in [(765,'레일',CORE),(885,'공통부',ACCENT),(1024,'맞춤부',PLASTIC),(1163,'몸통 내벽',SHELL),(1353,'간섭',DANGER)]:
        draw.rectangle((x*S,48*S,(x+18)*S,66*S),fill=color)
        text(x+29,57,word,21)
    draw.line((55*S,146*S,1485*S,146*S),fill='#D5E0E7',width=S)
    name='A-front-R.stl'
    base=read_skin(OLD)['body']
    wide=read_skin(NEW)['body']
    common=read_mesh(R/'common'/name)
    rail=merged('A')['Orin_cradle_M1'].m
    for i,(body,folder,title) in enumerate([(base,OLD,'말티즈 기준'),(wide,OLD,'폭 104%에 기존 패드 적용'),(wide,NEW,'폭 104%에 맞춰 재생성')]):
        x=55+i*484
        text(x+2,195,title,27,INK,True)
        custom=read_mesh(R/folder/'custom'/name)
        joint=read_mesh(R/folder/'joined'/name)
        overlap=body^joint
        objects=[(rail,CORE),(body,SHELL),(common,ACCENT),(custom,PLASTIC),(overlap,DANGER)]
        cut(x,232,objects,462,440,6.35,54.,34.)
        cut(x,683,objects,462,242,12.7,57.,11.)
        vol=abs(overlap.volume())
        clearance=body.min_gap(joint,6.)
        text(x+1,969,f'교차 체적 {vol:.2f} mm³' if vol>1e-5 else f'최소 간격 {clearance:.3f} mm',26,
             DANGER if vol>1e-5 else ACCENT,True)
    text(55,1032,'간격과 교차 체적은 지지대 한 개와 해당 몸통의 3차원 메시 전체에서 계산한 값이다.',22,MID)
    canvas.resize((1540,1080),Image.Resampling.LANCZOS).save(R/'comparison.png')

if __name__=='__main__':
    main()
