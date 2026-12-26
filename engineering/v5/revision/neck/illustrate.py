"""Render the old and current H1 assemblies with identical optics and add real tooth profiles."""
from upgrade import HERE,V5,eco,GEARS,teeth,upgrade,np,sys
from cad import head
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,str(V5/'modules'/'view'))
from explode import SCALE,render,studio
from frames import PALETTE
from plate import Page, TEAL, RUST, INK, SUB, PLUM, RULE, PAPER, point
from PIL import ImageDraw


def items(parts):
    for name,p in parts.items():
        key=p.kind
        if name in GEARS:key="tooth"
        if ('bush' in name or 'thrust' in name):key="bush"
        if ('bolt' in name or 'nut' in name or 'clip' in name or 'retainer' in name or name in ('Trunnion','Roll_output_E1')):key="hardware"
        src=p.m.to_mesh64()
        yield name,np.array(src.vert_properties[:,:3]),np.array(src.tri_verts),key


def gearing(pg,x,y,pitch):
    z1,z2,sc=(20,80,8.7) if pitch else (30,60,10.8)
    gap=(z1+z2)*.2*sc
    for j,z in enumerate((z1,z2)):
        base=np.array([x,y-(0 if j else gap)])
        pts=teeth(z,not j)*[sc,-sc]+base
        poly=[point(p) for p in pts]
        pg.brush.polygon(poly,fill=PLUM if j else TEAL)
        pg.brush.line(poly+[poly[0]],fill=INK,width=1)
        # Pitch circle and rotation center, not the machining bore.
        r=z*.2*sc
        for k in range(0,360,12):
            pg.brush.arc(point((*list(base-r),*list(base+r))),k,k+6,fill="#D7E8EE",width=2)
        pg.dot(base,6,PAPER)
        pg.text(base[0]+r+31,base[1],str(z)+"T",27,SUB,6)


def page(args,folder):
    PALETTE.update(tooth="945AB4",bush="16A58D",hardware="E5AB41")
    scene,mats=studio(args.samples)
    images=[]
    for k,parts in [('old',eco.modules_for('BP')['H1']),('new',head())]:
        SCALE[k]=8.7
        images.append(render(scene,mats,list(items(parts)),k,folder/(k+'.png'),args.scale,args.reuse))
    pg=Page(2400,1940)
    pg.text(86,84,"E1 목 구동부 개선",66,INK,14)
    pg.text(86,159,"두 서보를 받침에 고정하고, 접촉만 하던 원판과 축에 치형과 회전 전달면을 추가했습니다.",34,SUB,4)
    pg.text(2314,86,"H1    /    N1",35,TEAL,6,"rm")
    pg.line([(86,220),(2314,220)],RULE,2)
    pg.line([(1200,255),(1200,1212)],RULE,2)
    for i,layer in enumerate(images):
        x=86+i*1170
        tone=TEAL if i else RUST
        pg.line([(x,220),(x+88,220)],tone,7)
        pg.text(x,285,"N1   지지부와 치형 추가" if i else "E1   기존 배치",46,INK,6)
        pg.text(x,352,"탭 나사 4개 · 부시 3개 · D축 2개" if i else "서보 탭 체결구 없음 · 원형 축과 피치 원판",32,SUB,4)
        center=np.array((x+485,780.))+(layer.mid-images[0].mid)*layer.scale
        pg.shadow(center[0]+60,1147,494,51)
        pg.place(layer,center)
    pg.line([(86,1233),(2314,1233)],RULE,2)
    pg.text(86,1316,"중립 자세의 기어 위상",42,INK,6)
    pg.text(86,1391,"작은 기어의 골이 큰 기어의 이 끝을 마주 봅니다.",30,SUB,4)
    pg.text(86,1447,"청록색 입력 기어는 보라색 출력 기어와 반대로 돕니다.",30,SUB,4)
    pg.text(86,1555,"피치    끄덕임",31,TEAL,6)
    pg.text(364,1555,"서보 ±60°     /     머리 ±15°",30,INK,4)
    pg.text(86,1619,"롤        기울임",31,TEAL,6)
    pg.text(364,1619,"서보 ±24°     /     머리 ±12°",30,INK,4)
    pg.text(86,1739,"점선은 피치원이고 가운데 점은 축 중심입니다.",28,SUB,4)
    for i,x in enumerate((1335,1960)):
        pg.text(x,1316,("피치   4:1","롤   2:1")[i],39,INK,6,"mm")
        gearing(pg,x,1641,i==0)
    pg.line([(86,1830),(2314,1830)],RULE,2)
    pg.text(86,1888,"기어는 모듈 0.4, 압력각 20°입니다. 20T 서보 스플라인과 탭 구멍은 실물을 측정한 후 가공해야 합니다.",29,SUB,4)
    pg.export(args.output)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--layers',type=Path)
    ap.add_argument('--output',type=Path,default=HERE/'compare.png')
    ap.add_argument('--samples',type=int,default=20)
    ap.add_argument('--scale',type=float,default=1.18)
    ap.add_argument('--reuse',action='store_true')
    args=ap.parse_args()
    with TemporaryDirectory() as scratch:
        folder=(args.layers or Path(scratch)).resolve()
        folder.mkdir(exist_ok=True,parents=True)
        page(args,folder)
