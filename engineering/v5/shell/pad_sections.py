"""2-D cut views of reimported four-shoe STL sets in V5 coordinates."""
from functools import lru_cache
import csv
import os
from itertools import product

from PIL import Image, ImageDraw, ImageFont, ImageChops
import trimesh

from pads import HERE, OUT, read_mesh, solid, assembly, LOCATIONS

S=2
W,H=1770,1290
PAPER='#FFFFFF'
INK='#142D40'
MUTE='#50677C'
CLOUD='#F2F6F7'
RULE='#D9E4E7'
COLORS={'pad':'#126A5B', 'frame':'#445D76', 'board':'#4B9AB0', 'skin':'#B7884E',
        'battery':'#E3AB5B','electronics':'#E3AB5B','wiring':'#E3AB5B'}
canvas=Image.new('RGB',(W*S,H*S),PAPER)
draw=ImageDraw.Draw(canvas)

@lru_cache(None)
def font(size,bold):
    filename=os.getenv('V5_KOREAN_FONT','/System/Library/Fonts/AppleSDGothicNeo.ttc')
    return ImageFont.truetype(filename,size*S,index=0 if os.getenv('V5_KOREAN_FONT') else (6 if bold else 2))

def label(x,y,s,size=24,bold=False,color=INK,anchor='lm'):
    draw.text((round(x*S),round(y*S)),s,fill=color,font=font(size,bold),anchor=anchor)

def rect(x,y,w,h,c):
    draw.rectangle((round(x*S),round(y*S),round((x+w)*S),round((y+h)*S)),fill=c)

def pane(x,y,objects,section):
    width,height=374,451
    panel=Image.new('RGB',(width*S,height*S),CLOUD)
    d=ImageDraw.Draw(panel)
    scale=6.12
    def project(xx,zz):
        return round((width/2+(xx-49)*scale)*S),round((height-16-zz*scale)*S)
    for xx in range(20,81,10):
        d.line([project(xx,-4),project(xx,75)],fill=RULE,width=S)
    for zz in range(0,71,10):
        d.line([project(15,zz),project(85,zz)],fill=RULE,width=S)
    for shape,category in objects:
        section_polys=shape.rotate((-90.,0.,0.)).slice(-section).to_polygons()
        mask=Image.new('1',panel.size,0)
        for p in section_polys:
            if len(p)<3:continue
            pts=[project(a,b) for a,b in p]
            piece=Image.new('1',panel.size,0)
            ImageDraw.Draw(piece).polygon(pts,fill=1)
            mask=ImageChops.logical_xor(mask,piece)
        panel.paste(COLORS.get(category,COLORS['frame']),(0,0,*panel.size),mask)
    canvas.paste(panel,(x*S,y*S))

def main():
    label(54,57,'몸통과 프레임 사이의 지지 패드',43,True)
    label(56,107,'오른쪽 레일의 실제 단면  ·  가로 X, 세로 Z  ·  격자 한 칸 10 mm',24,False,MUTE)
    xx=817
    for tag,txt,w in [('pad','패드',124),('skin','외장',124),('frame','프레임',142),('board','Jetson',146),('battery','전원부',129)]:
        rect(xx,51,24,24,COLORS[tag])
        label(xx+34,63,txt,22,True)
        xx+=w
    rect(54,143,1660,1,RULE)
    for j,txt in enumerate(('앞','뒤')):
        yy=227+j*482
        label(55,yy+32,txt,31,True)
        label(55,yy+78,('Y -7','Y 38.5')[j],19,True,MUTE)
        label(55,yy+111,'mm',19,False,MUTE)
    with (HERE/'pad-fit.csv').open() as f:
        fits=list(csv.DictReader(f))
    for i,(version,mode) in enumerate(product('AB',('print','felt'))):
        x=155+i*393
        label(x+1,187,version+('   인쇄형' if mode=='print' else '   라이너'),27,True)
        mass=sum(float(r['solid_g_at_1.20']) for r in fits if (r['frame'],r['cover'])==(version,mode))
        label(x+372,187,f'4개  {mass:.2f} g',21,False,MUTE,'rm')
        set4=solid(trimesh.load_mesh(OUT/f'{version}-{mode}-pads.stl'))
        frame=assembly(version)
        objects=[(p.m,p.kind) for p in frame.values()]+[(read_mesh(OUT/f'{mode}-body.stl'),'skin'),(set4,'pad')]
        for j,(_,y,_,_) in enumerate(LOCATIONS):
            pane(x,227+j*482,objects,y)
    label(55,1204,'상단과 옆턱에 각각 0.35 mm, 바닥에는 수직으로 0.65 mm를 남겨 탄성 시트를 맞춘다.',24,True)
    label(55,1248,'시트와 접착층은 생략했다. 뒤 패드는 접착 없이 분리하며, 전원선·등판·꼬리와 구동계를 분리한 뒤 보드를 뒤로 뺀다.',22,False,MUTE)
    canvas.resize((W,H),Image.Resampling.LANCZOS).save(HERE/'pad-sections.png')

if __name__=='__main__':
    main()
