"""B0520 pull-out check and sectional views of the two generated H1 alternatives.

The case and cable are nominal envelopes. The upper-size test assigns the
complete depth increment to the lens, with the body kept at the same datum.
"""
from __future__ import annotations
import os
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageChops
from compare import R, OLD, NEW, read_skin
from regenerate import OUT, write_table, read_mesh, merged, combine, cyl
from geometry import block

STROKE=50.
S=2
FIELD='#F0F5F6'
BODY='#BE732B'
HOLDER='#157069'
SKIN='#466E84'
INK='#172D40'
MUTE='#4C6376'
LINE='#D5E1E7'


def pullout():
    frames={v:merged(v) for v in 'AB'}
    results=[]
    for model in (OLD,NEW,'felt'):
        if model=='felt':
            skin=read_mesh(OUT/'felt-head.stl')
            holder=read_mesh(OUT/'felt-head-mount.stl')
        else:
            skin=read_skin(model)['head']
            holder=read_mesh(R/model/'joined'/'head.stl')
        for variant,frame in frames.items():
            for label,w,h,d in [('nominal',15.,19.5,17.3),('lens_plus_0.5',15.1,19.6,17.8)]:
                # Exact swept solids for the straight +Y stroke, lead included.
                case=block([27.6,-108.9+STROKE/2.,236.9],[w,11.+STROKE,h])
                front=-103.4-d
                back=-114.2+STROKE
                lens=cyl([27.6,(front+back)/2.,239.15],1,6.4,back-front,48)
                stub=cyl((27.6,-106.,219.25),2,2.,16.5,48)
                cable=(stub+stub.translate((0,STROKE,0))).hull()
                whole=combine(case,lens,cable)
                rest={k:p.m for k,p in frame.items() if k!='Eye_camera'}
                rest.update({'head':skin,'holder':holder})
                for part,other in rest.items():
                    gap=whole.min_gap(other,6.)
                    common=abs((whole^other).volume())
                    results.append([model,variant,label,part,STROKE,round(gap,6),round(common,6)])
                    if gap<.05 or common>1e-5:
                        raise ValueError(results[-1])
                wire=cable.min_gap(holder,6.)
                results.append([model,variant,label,'lead_vs_holder',STROKE,round(wire,6),
                                round(abs((cable^holder).volume()),6)])
                if wire<1.09:
                    raise ValueError('Check cable outlet')
    write_table(R/'camera-pullout.csv',['profile','frame','case','obstacle','rearward_mm',
                  'min_gap_cap6_mm','overlap_mm3'],results)
    print(len(results),'camera stroke checks')


@lru_cache(None)
def font(px,bold):
    filename=os.getenv('V5_KOREAN_FONT','/System/Library/Fonts/AppleSDGothicNeo.ttc')
    return ImageFont.truetype(filename,S*px,index=0 if os.getenv('V5_KOREAN_FONT') else (6 if bold else 2))


def chart():
    width,height=1680,1085
    im=Image.new('RGB',(S*width,S*height),'white')
    draw=ImageDraw.Draw(im)
    def text(x,y,s,px=23,c=INK,bold=False):
        draw.text((x*S,y*S),s,c,font=font(px,bold),anchor='lm')

    frame=merged('A')
    layers=[(read_skin(OLD)['head'],SKIN),(read_mesh(R/OLD/'joined'/'head.stl'),HOLDER),
            (frame['Eye_camera'].m,BODY)]
    text(56,62,'B0520 카메라와 머리 홀더',43,INK,True)
    text(56,111,'기존 말티즈 인쇄형  ·  중립 자세  ·  두 단면의 격자 한 칸 5 mm',23,MUTE)
    for x,c,s in [(990,SKIN,'외장'),(1120,HOLDER,'머리 홀더'),(1300,BODY,'카메라 및 하부선')]:
        draw.rectangle((S*x,S*55,S*(x+19),S*74),fill=c)
        text(x+30,65,s,22,INK,True)
    draw.line((56*S,146*S,1624*S,146*S),fill=LINE,width=S)

    def pane(x,side):
        w,h=770,613
        scale=12.65
        cx=-117.0 if side else 27.6
        cz=232.8
        pic=Image.new('RGB',(S*w,S*h),FIELD)
        d=ImageDraw.Draw(pic)
        def point(u,v):
            return (round(S*(w/2+(u-cx)*scale)),round(S*(h/2-(v-cz)*scale)))
        for u in range(-150,70,5):
            d.line([point(u,200),point(u,265)],fill=LINE,width=S)
        for v in range(200,265,5):
            d.line([point(-155,v),point(70,v)],fill=LINE,width=S)
        for obj,color in layers:
            if side:
                piece=obj.transform(((0.,1.,0.,0.),(0.,0.,1.,0.),(1.,0.,0.,0.))).slice(27.6)
            else:
                piece=obj.rotate((-90.,0.,0.)).slice(106.5)
            mask=Image.new('1',pic.size,0)
            for path in piece.to_polygons():
                poly=Image.new('1',pic.size,0)
                ImageDraw.Draw(poly).polygon([point(a,b) for a,b in path],fill=1)
                mask=ImageChops.logical_xor(mask,poly)
            pic.paste(color,(0,0,*pic.size),mask)
        if side:
            for u in range(-146,-121,2):
                d.line([point(u,239.15),point(u+1.1,239.15)],fill=INK,width=S*2)
            d.polygon([point(-146,239.15),point(-144.9,239.65),point(-144.9,238.65)],fill=INK)
        im.paste(pic,(x*S,235*S))

    text(56,194,'측면  ·  광축을 지나는 X = 27.6 mm',25,INK,True)
    text(853,194,'정면  ·  케이블 출구 근처 Y = -106.5 mm',25,INK,True)
    pane(56,True)
    pane(853,False)
    text(56,892,'렌즈 앞끝 Y = -120.7 mm',26,HOLDER,True)
    text(56,931,'기존 눈 창의 지름은 14.2 mm다. 점선은 광축 방향이다.',22,MUTE)
    text(853,892,'폭 6.2 mm의 후면 개방 슬롯',26,HOLDER,True)
    text(853,931,'지름 4 mm로 가정한 하부선 양옆으로 1.10 mm씩 남는다.',22,MUTE)
    draw.line((56*S,975*S,1624*S,975*S),fill=LINE,width=S)
    text(56,1025,'본체 깊이와 경통 지름, 광축과 전선 출구 위치는 실측 전의 가정이다. 도면에서 시야각이나 케이블의 굽힘 여유는 판정할 수 없다.',21,MUTE)
    im.resize((width,height),Image.Resampling.LANCZOS).save(R/'camera-section.png')

if __name__=='__main__':
    pullout()
    chart()
