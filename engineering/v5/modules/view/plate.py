"""Typeset the exploded view and the registered cover comparison."""
from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2
INK = "#142F40"
SUB = "#4C6778"
PAPER = "#FCFDFC"
RULE = "#CEDADD"
TEAL = "#126D63"
RUST = "#B74D39"
PLUM = "#744B9D"
ACCENTS = {"H1": RUST, "C1": TEAL, "T1": PLUM}


class Layer:
    """Isolated orthographic projection. Positions remain in world mm."""
    def __init__(self, path, mid, projection, scale, fidelity, count, size):
        self.im = Image.open(path).convert("RGBA")
        assert self.im.size == size, f"Rerender layer after a change in geometry: {path}"
        self.mid = mid
        self.projection = projection
        self.scale = scale
        self.size = np.array(size) / fidelity
        self.count = count

    def screen(self, origin, pos):
        return np.asarray(origin) + (np.asarray(pos) @ self.projection - self.mid) * self.scale

    def center(self, ref, origin, scale):
        return np.asarray(origin) + (self.mid - ref.mid)*scale


def point(coords):
    return tuple(round(v*S) for v in coords)


@lru_cache(None)
def face(px, bold):
    if os.getenv("V5_KOREAN_FONT"):
        return ImageFont.truetype(os.environ["V5_KOREAN_FONT"], S*px)
    if Path("/System/Library/Fonts/AppleSDGothicNeo.ttc").exists():
        return ImageFont.truetype("/System/Library/Fonts/AppleSDGothicNeo.ttc", S*px, index=bold)
    font = "Bold" if bold >= 6 else "Regular"
    return ImageFont.truetype(f"/usr/share/fonts/opentype/noto/NotoSansCJK-{font}.ttc", S*px, index=1)


class Page:
    def __init__(self, w, h):
        self.size = w, h
        self.paper = Image.new("RGB", point(self.size), PAPER)
        self.brush = ImageDraw.Draw(self.paper)

    def export(self, path):
        self.paper.resize(self.size, Image.Resampling.LANCZOS).save(path)
        print("Saved", path)

    def text(self, x, y, label, px=34, color=INK, weight=4, anchor="lm"):
        font = face(px, weight)
        self.brush.text(point((x,y)), label, fill=color, font=font, anchor=anchor)

    def line(self, coords, color=RULE, width=2):
        self.brush.line([point(xy) for xy in coords], fill=color, width=round(width*S), joint="curve")

    def dot(self, xy, radius, color):
        x,y = xy
        self.brush.ellipse(point((x-radius,y-radius,x+radius,y+radius)), fill=color)

    def shadow(self, x, y, width, height, opacity=48):
        # Schematic contact cue only. It carries no mechanical dimensions.
        for factor, power in [(1.0,.7), (.63,1.0)]:
            w, h = width*factor, height*factor
            mask = Image.new("L", point((2*w, 5*h)), 0)
            ImageDraw.Draw(mask).ellipse(point((w/2,2*h,1.5*w,3*h)), round(opacity*power))
            mask = mask.filter(ImageFilter.GaussianBlur(h*S*.64))
            start = point((x-w,y-2.5*h))
            self.paper.paste("#273C46", (*start,start[0]+mask.width,start[1]+mask.height), mask)

    def place(self, src, center, scale=None, opacity=1, xray=False):
        k = (scale or src.scale)/src.scale
        size = point(src.size*k)
        im = src.im.resize(size, Image.Resampling.LANCZOS)
        xy = point(np.asarray(center)-src.size*k/2.)
        mask = im.getchannel("A")
        if xray:
            outline = mask.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(1.4))
            self.paper.paste(PAPER, (*xy, xy[0]+size[0], xy[1]+size[1]), outline.point(lambda x: round(x*.84)))
        if opacity < 1:
            mask = mask.point(lambda x: round(x*opacity))
        self.paper.paste(im, xy, mask)

    def dashed(self, p, q, color):
        p, q = np.asarray(p), np.asarray(q)
        n = round(np.linalg.norm(q-p) / 23)
        gap = (q-p)/n
        self.line([p,q], "#FFFFFF", 9)
        for i in range(n):
            self.line([p+gap*(i+.17), p+gap*(i+.83)], color, 4)
        for v in (p,q):
            self.dot(v, 15, "#FFFFFF")
            self.dot(v, 11, color)
            self.dot(v, 4, "#FFFFFF")

    def heading(self, title, sub):
        self.text(100, 90, title, 70, INK, 14)
        self.text(100, 169, sub, 34, SUB, 4)

    def legend(self, x, y, width, key, head, desc, color):
        self.line([(x, y), (x+width, y)], RULE, 2)
        self.line([(x, y), (x+76, y)], color, 6)
        self.text(x, y+66, key, 52, color, 14)
        self.text(x+96, y+66, head, 49, INK, 6)
        self.text(x, y+134, desc, 34, SUB, 4)


def overlay(pg, images, center, scale, layers):
    """Place all selected layers using a shared model origin, never per-layer fits."""
    for key, opacity in layers:
        src = images[key]
        pg.place(src, src.center(images["skin"],center,scale), scale, opacity)


def plate(path, images, joints):
    pg = Page(2400, 1456)
    pg.heading("공통 모듈 분해도", "말티즈 A안은 머리와 꼬리를 몸통에서 따로 분리하도록 설계했습니다.")
    centers = {"H1": (330,565), "C1": (1180,735), "T1": (2055,835)}
    for x,y,w,h in ((329,872,324,38), (1197,1064,714,72), (2055,1012,406,35)):
        pg.shadow(x,y,w,h)
    for mod, center in centers.items():
        pg.place(images[mod], center)
    dock = images["dock"]
    center = dock.center(images["C1"], centers["C1"], images["C1"].scale)
    pg.place(dock, center, opacity=.82, xray=True)
    for mod in ("H1","T1"):
        a = images[mod].screen(centers[mod],joints[mod])
        b = images["C1"].screen(centers["C1"],joints[mod])
        pg.dashed(a, b, ACCENTS[mod])
        print(mod,"attachment",a,"to",b)

    pg.text(633, 427, "목 결합부", 34, RUST, 6, "mm")
    pg.text(633, 473, "고정 핀 2개", 30, SUB, 4, "mm")
    pg.text(1743, 626, "꼬리 결합부", 34, PLUM, 6, "mm")
    pg.text(1743, 672, "볼트 4개", 30, SUB, 4, "mm")
    pg.shadow(2107,444,356,34,34)
    overlay(pg, images, (2107,249), 1.24, [("skin", 1.), ("core", .86), ("fit", .80)])
    pg.text(2107, 503, "말티즈 외피 장착 예", 30, SUB, 4, "mm")
    pg.legend(100,1190,528,"H1","머리","카메라 · 끄덕임 · 기울임", RUST)
    pg.legend(734,1190,914,"C1","몸통","Jetson · 배터리 · 전원 회로 · 목 좌우 회전", TEAL)
    pg.legend(1754,1190,546,"T1","꼬리","서보 · 연결봉 · 회전축", PLUM)
    pg.text(100, 1405, "점선은 각 결합면의 기준점을 잇습니다. 몸통 뒤쪽의 꼬리 결합부는 투시로 표시했습니다.", 27, SUB, 2)
    pg.text(2300, 1405, "M1   /   A", 28, TEAL, 6, "rm")
    pg.export(path)


def compare(path, images):
    pg = Page(2400, 1320)
    pg.heading("견종마다 바뀌는 부품", "몸통과 구동부를 재사용하고, 새 외피 안쪽에 맞게 고정구와 패드를 설계합니다.")
    centers = [(431,613), (1200,613), (1969,613)]
    scale = 2.21
    for i, center in enumerate(centers):
        pg.shadow(center[0],944 if i==2 else 890,514,52,34)
        modes = [
            [("core", 1.)],
            [("core", .17), ("fit", 1.)],
            [("skin", 1.)],
        ]
        overlay(pg, images, center, scale, modes[i])
    pg.legend(100,1030,662,"01","공통 기구","머리 H1 · 몸통 C1 · 꼬리 T1", TEAL)
    pg.legend(869,1030,662,"02","견종별 고정구","머리 고정구 · 몸통 패드 4개 · 꼬리 소켓", PLUM)
    pg.legend(1638,1030,662,"03","견종별 외피","말티즈 4색 출력 예시", "#956628")
    pg.text(100, 1264, "같은 시점과 축척으로 표시했습니다. 두 번째 그림은 장착 위치가 보이도록 공통 기구를 흐리게 처리했습니다.", 27, SUB, 2)
    pg.text(2300, 1264, "M1   /   A", 28, TEAL, 6, "rm")
    pg.export(path)
