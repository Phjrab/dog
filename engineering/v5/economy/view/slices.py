"""Compare four registered longitudinal cuts using the nominal A-body CAD."""
from __future__ import annotations
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import trimesh

from common import HERE, V5, LEFT, Page, INK, SUB, RULE, PAPER, S, point, models, intro
from sections import cut, colors
from geometry import PIVOT, solid
from inspect_model import skins

C = {**colors, "shell":"#B39160", "mount":"#A685C7"}
MAIN, OPTIC, TAIL = 3.5, 27.6, 41.5


def physical_layers():
    fixed = [(m,"shell") for m in skins("print").values()]
    for name in ("print-head-mount", "print-tail-mount", "A-print-pads"):
        mesh = trimesh.load_mesh(V5/"shell"/"assembled"/(name+".stl"))
        fixed.append((solid(mesh),"mount"))
    return fixed


def draw_cut(pg, xy, span, scale, layers, x, *, primary=False):
    """Crop after clipping on the mesh plane. Opposite-winding contours remain voids."""
    ymin, zmin, ymax, zmax = span
    w,h = round((ymax-ymin)*scale),round((zmax-zmin)*scale)
    frame = Page(w,h)
    def p(y,z):
        return (y-ymin)*scale,(zmax-z)*scale
    for y in np.arange(np.ceil(ymin/25.)*25, ymax, 25):
        col = "#DAE4E7" if y == 0 else "#EBF0F2"
        frame.line([p(y,zmin),p(y,zmax)],col,1)
    for z in np.arange(np.ceil(zmin/25.)*25, zmax, 25):
        col = "#DAE4E7" if z == 0 else "#EBF0F2"
        frame.line([p(ymin,z),p(ymax,z)],col,1)
    for mesh,kind in layers:
        l,b,t,r,e,u = mesh.bounding_box()
        if not (l < x < r and b < ymax and e > ymin and t < zmax and u > zmin):
            continue
        polygons = []
        for ring in cut(mesh, 0, x):
            if len(ring)<3:
                continue
            area = np.sum(ring[:,0]*np.roll(ring[:,1],-1) - ring[:,1]*np.roll(ring[:,0],-1))
            polygons.append((area,[point(p(y,z)) for y,z in ring]))
        if not polygons:
            continue
        mask = Image.new("L", frame.paper.size)
        draw = ImageDraw.Draw(mask)
        for area, points in sorted(polygons, key=lambda item: -abs(item[0])):
            draw.polygon(points, 255 if area>0 else 0)
        frame.paper.paste(C[kind],(0,0,w*S,h*S),mask)
        for _, points in polygons:
            frame.brush.line(points+[points[0]], "#735734" if kind=="shell" else "#284557", width=2, joint="curve")
    if primary:
        for y,z,text in [(17,76,"Jetson"),(33,41,"RRC2054"),(-16,137,"PCB"),(-12,116,"PMM")]:
            xx,yy=p(y,z)
            frame.text(xx,yy,text,21,INK if text=="RRC2054" else PAPER,6,"mm")
        px,py = p(*PIVOT[1:])
        frame.line([(px,py),(px+105,py-130),(px+259,py-130)], INK, 2.2)
        frame.dot((px,py),13,INK)
        frame.dot((px,py),8,"white")
        frame.dot((px,py),4,INK)
        frame.text(px+285,py-148,"목 피벗",27,INK,6)
        frame.text(px+285,py-110,"Z 189",24,SUB,4)
        for x0,y0,label in [(35,h-27,"앞쪽"),(w-95,h-27,"뒤쪽")]:
            frame.text(x0,y0,label,23,SUB,4)
        begin,base=w-168,42
        frame.line([(begin,base-9),(begin,base),(begin+scale*25,base),(begin+scale*25,base-9)],INK,2)
        frame.text(begin+scale*25/2,base+25,"25 mm",23,SUB,4,"mm")
    pg.paper.paste(frame.paper, point(xy))
    pg.brush.rectangle((*point(xy),*point((xy[0]+w,xy[1]+h))), outline=RULE, width=2)


def make(path, variants):
    fixed = physical_layers()
    h1 = variants[1]["H1"]
    lo, hi = np.array(h1["Pitch_wheel"].m.bounding_box()).reshape(2,3)
    pitch = (lo[0]+hi[0])/2
    assert len(cut(h1["Pitch_input"].m,0,pitch)) > 0
    pg = Page(2400,2080)
    intro(pg,"4축 구동부 단면 비교","두 안에서 몸통, 목 피벗 주변, 카메라, 꼬리 구동부를 각각 같은 위치에서 잘랐습니다. 단위는 mm입니다.")
    pg.line([(1200,245),(1200,1893)], RULE, 2)
    for i, (a, groups) in enumerate(zip(LEFT, variants)):
        layers = fixed + [(p.m,p.kind) for mod in groups.values() for p in mod.values()]
        pg.text(a+1060,278,f"몸통  ·  X = {MAIN:g}",29,SUB,4,"rm")
        draw_cut(pg,(a,335),(-165,-9,165,304),3.22,layers,MAIN,primary=True)
        cuts = [
            ("목 피치",pitch,(-107,153,-23,263)),
            ("B0520",OPTIC,(-129,169,-45,279)),
            ("꼬리",TAIL,(33,10,117,120)),
        ]
        for j,(label,x,span) in enumerate(cuts):
            xx = a + 363*j
            pg.text(xx,1400,f"{label}  ·  X = {x:g}",28,INK,6)
            draw_cut(pg,(xx,1442),span,4,layers,x)
    items=(("drive","서보"),("joint","회전부"),("frame","프레임"),("board","Jetson"),("battery","배터리"),
           ("electronics","전원부"),("optics","카메라"),("mount","고정구"),("shell","외피"))
    for j,(key,label) in enumerate(items):
        x=83+255*j
        pg.dot((x+10,1949),12,C[key])
        pg.text(x+39,1949,label,28,INK,4)
    pg.text(82,2020,"목 피벗을 몸통 단면에 투영했습니다. E1의 목 피치 단면에서 맞닿은 보라색 원은 기어의 피치원입니다. 격자 한 칸은 25 mm입니다.",27,SUB,2)
    pg.export(path)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=HERE)
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    make(args.out/"sections.png",models())
