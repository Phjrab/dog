"""Render the two four-axis architectures at fixed scale, camera and offsets."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import tempfile
import numpy as np

from common import (HERE, V5, MODS, LEFT, ID, ACCENT, Page, INK, SUB, RULE, models, intro)
from explode import studio, render, SCALE
from slices import make as sections

# The displacement is for illustration, never applied to the CAD files.
OFFSET = {"H1": np.array((0.,0.,38.)), "C1": np.zeros(3), "T1": np.array((0.,66.,0.))}
CENTER = np.array((44.,-125.))
K = 3.54  # px / mm


def pricing():
    """Source quantities and VAT-inclusive prices from the two local purchase records."""
    with (V5/"design"/"servos.csv").open() as f:
        old = list(csv.DictReader(f))
    with (V5/"economy"/"electrical"/"stock.csv").open() as f:
        new = [r for r in csv.DictReader(f) if r["model"]=="MG92B"]
    dates = {r["checked_KST"][:10] for r in old+new}
    m1 = sum(int(r["qty"])*int(r["krw_vat_included"]) for r in old)
    e1 = sum(int(r["qty"])*int(r["unit_krw_vat_included"]) for r in new)
    assert sum(int(r["qty"]) for r in old)==3 and sum(int(r["qty"]) for r in new)==4
    assert e1>0 and m1>0 and e1==sum(int(r["subtotal_krw_vat_included"]) for r in new)
    return m1,e1," · ".join(sorted(dates))


MOTORS = (("2XC430-W250-T", "XL330-M288-T", "XL330-M288-T"), ("MG92B", "MG92B", "MG92B"))


def pieces(groups):
    result = []
    for module in MODS:
        for key, part in groups[module].items():
            mesh = part.m.to_mesh64()
            verts = np.asarray(mesh.vert_properties[:,:3]) + OFFSET[module]
            result.append((key, verts, np.asarray(mesh.tri_verts), part.kind))
    return result


def markers(pg, x, layers, anchor, groups, variant):
    """Keep callouts registered to actual drive housings in the camera plane."""
    names = ("H1   끄덕임 · 기울임", "C1   목 회전", "T1   꼬리")
    styles = ((475,432),(475,612),(801,758))
    for label, module, (u,v), drive in zip(names, MODS, styles, MOTORS[variant]):
        motors = [p for p in groups[module].values() if p.kind == "drive"]
        assert motors
        targets = []
        for p in motors:
            box = np.asarray(p.m.bounding_box()).reshape(2,3)
            at = box.mean(axis=0) + OFFSET[module]
            if module == "H1":
                at[0] += (box[1,0]-box[0,0])*.31
            if module == "C1":
                at[1] -= (box[1,1]-box[0,1])*.36
            targets.append(layers.screen(anchor, at))
        for j,target in enumerate(sorted(targets, key=lambda xy: xy[1])):
            if module=="T1":
                end = (x+u+40,v+86)
                elbow = (x+u+40, v+107)
            else:
                end = (x+u-19, v+j*26+17)
                elbow = (x+u-75, v+j*26+17)
            line = (target,elbow,end)
            pg.line(line,"white",6)
            pg.line(line,INK,2.3)
            pg.dot(target,11,"white")
            pg.dot(target,7,INK)
            pg.dot(target,3,"white")
        pg.text(x+u,v,label,36,INK,6)
        pg.text(x+u,v+50,drive+f"  ×  {len(motors)}",29,SUB,4)
        if module=="H1":
            detail = ("하나의 서보로 두 축 구동", "감속비   끄덕임 4:1  ·  기울임 2:1")
            pg.text(x+u,v+96,detail[variant],27,ACCENT[variant],4)


def draw(pg, side, layer, groups, total):
    x = LEFT[side]
    offset = np.array((x+530,782.))
    anchor = offset + (layer.mid-CENTER)*K
    pg.shadow(x+438,1170,498,49)
    pg.shadow(x+925,1063,218,27,33)
    pg.place(layer,anchor)
    markers(pg,x,layer,anchor,groups,side)
    counts = [sum(p.kind=="drive" for p in groups[k].values()) for k in MODS]
    assert counts==([1,1,1] if side==0 else [2,1,1])
    pg.text(x+1062,278,f"서보 {sum(counts)}개  ·  구동축 4개",31,SUB,4,"rm")
    pg.line([(x,1275),(x+1062,1275)],RULE,2)
    pg.text(x,1343,"서보 합계",36,INK,6)
    pg.text(x+1062,1343,f"{total:,}원",55,ACCENT[side],14,"rm")


def compare(path, variants, work, scale, samples, reuse):
    scene, mats = studio(samples)
    pg = Page(2400,1550)
    m1,e1,dates = pricing()
    diff = f"{abs(m1-e1):,}원({abs(1-e1/m1)*100:.1f}%)"
    message = "두 안의 서보 구입비가 같습니다." if m1==e1 else f"서보 구입비는 M1보다 {diff} " + ("적습니다." if m1>e1 else "많습니다.")
    intro(pg,"4축 서보 배치와 비용", "E1은 5 V PWM 서보 MG92B를 각 축에 하나씩 사용합니다. " + message)
    pg.line([(1200,243),(1200,1393)],RULE,2)
    # The E1 pitch diameter is along Y for X shafts, X for Y shafts.
    h1 = variants[1]["H1"]
    def diameter(key, axis):
        lo, hi = np.array(h1[key].m.bounding_box()).reshape(2,3)
        return hi[axis]-lo[axis]
    assert np.isclose(diameter("Pitch_wheel",1)/diameter("Pitch_input",1),4.)
    assert np.isclose(diameter("Roll_wheel",0)/diameter("Roll_pinion",0),2.)
    for i,(key,groups) in enumerate(zip(ID, variants)):
        SCALE[key] = K
        layer = render(scene,mats,pieces(groups),key,work/(key+".png"),scale,reuse)
        draw(pg,i,layer,groups,(m1,e1)[i])
    pg.text(82,1440,f"디바이스마트 {dates} 기준으로 부가세를 포함한 서보 가격입니다. 감속기, 제어기, 배선, 배송비는 제외했습니다.",28,SUB,2)
    pg.text(82,1490,"주황색은 서보 장착 공간입니다. 같은 축척에서 머리를 위로 38 mm, 꼬리를 뒤로 66 mm 벌려 놓았습니다.",28,SUB,2)
    pg.export(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=HERE)
    ap.add_argument("--scale",type=float,default=1.12)
    ap.add_argument("--samples",type=int,default=20)
    ap.add_argument("--layers",type=Path)
    ap.add_argument("--reuse",action="store_true",help="Only for typography changes, never after CAD edits")
    opts = ap.parse_args()
    opts.out.mkdir(parents=True,exist_ok=True)
    variants = models()
    with tempfile.TemporaryDirectory() as tmp:
        work = (opts.layers or Path(tmp)).resolve()
        work.mkdir(parents=True,exist_ok=True)
        compare(opts.out/"compare.png",variants,work,opts.scale,opts.samples,opts.reuse)
    sections(opts.out/"sections.png",variants)


if __name__=="__main__":
    main()
