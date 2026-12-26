"""Render the B-prime intake, P3766 and two exhaust ducts from local inputs.

From the repo root, use Python 3.11 and engineering/v5/design/requirements.txt.
Generate the private cache using thermal/oem/build_cache.py, then run
python -B engineering/v5/thermal/view/airflow.py /path/outside/repo/p3766.npz
No vendor geometry is written to this project by this script.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import tempfile

import bpy
from mathutils import Vector
import numpy as np
import trimesh
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from scipy.interpolate import PchipInterpolator

HERE = Path(__file__).resolve().parent
THERMAL = HERE.parent
V5 = THERMAL.parent
sys.path[:0] = [str(V5/"motion"), str(V5/"modules"/"view")]
from frames import aim, color, softbox
from plate import Page, INK, SUB, RULE, PAPER, S, point

# All world coordinates in millimetres. The drawing itself is an orthographic projection.
SHIFT = np.array([-46., -9., 58.4])
FAN = np.array([-2., 33.01, 88.266])
EYE = np.array([.31, -1., .84])
EYE /= np.linalg.norm(EYE)
RIGHT = np.cross([0,0,1], EYE)
RIGHT /= np.linalg.norm(RIGHT)
PROJECTION = np.column_stack((RIGHT, -np.cross(EYE, RIGHT)))
SCALE = 8.
ORIGIN = np.array([0., 16., 89.])
MID = np.array([1200., 917.])
COOL, WARM = "#00877D", "#D45B19"
SIZE = (2400,1776)


def pixel(xyz):
    return (np.asarray(xyz)-ORIGIN) @ PROJECTION * SCALE + MID


def material(name, rgb, metal=.05, rough=.48):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bs = mat.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = color(rgb)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    if rgb in ("1c252f","232b34"):
        bs.inputs["Specular IOR Level"].default_value = .14
        bs.inputs["Roughness"].default_value = .66
    return mat


def load_oem(path):
    with np.load(path, allow_pickle=False) as src:
        v, f, s, rgba = (src[k] for k in ("vertices","faces","solid","rgba"))
    if f.shape != (len(s),3) or rgba.shape != (len(f),4) or f.min()<0 or f.max()>=len(v):
        raise ValueError("Unexpected cache format")
    if len(np.unique(s))!=1393 or not np.allclose(np.r_[v.min(0),v.max(0)],
            [-5.5,-18.75,-4.9,97.5,72.,29.866],rtol=0,atol=.045):
        raise ValueError("Expected the P3766-P3768SKU4-P3767ENVELOPE source frame")
    rotor = v[f[s==274].ravel()]+SHIFT
    assert np.linalg.norm((rotor.min(0)+rotor.max(0))[:2]/2-FAN[:2]) < .1
    assert np.isclose(v[f[s==269].ravel(),2].max()+SHIFT[2],FAN[2],atol=1e-3)
    print("P3766",len(f),"triangles",len(np.unique(s)),"solids")
    # Preserve available OEM face colors. Only replace unstyled default-grey faces.
    fallback = (rgba == [172,174,177,255]).all(axis=1)
    for idx, rgb in ((273,(35,43,52)), (274,(28,37,47)), (275,(19,93,68))):
        rgba[fallback & (s==idx),:3] = rgb
    palette, material_indices = np.unique(rgba.view("<u4").ravel(),return_inverse=True)
    materials = []
    for i,channels in enumerate(palette.view("u1").reshape(-1,4)):
        rgb = bytes(channels[:3]).hex()
        metal = .04 if rgb in ("1c252f","232b34","135d44") else .27
        materials.append(material(f"STEP {i}",rgb,metal,.42))
    return v + SHIFT, f, materials, material_indices


def assembly(scene, name, verts, faces, materials, ids=None):
    """Bulk-create the OEM triangles so the input faces retain their own colors."""
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(verts))
    mesh.loops.add(3*len(faces))
    mesh.polygons.add(len(faces))
    mesh.vertices.foreach_set("co", np.ascontiguousarray(verts*.001,dtype="f4").ravel())
    mesh.polygons.foreach_set("loop_start", np.arange(0,len(faces)*3,3,dtype="i4"))
    mesh.polygons.foreach_set("vertices",np.ascontiguousarray(faces,dtype="i4").ravel())
    mesh.shade_flat()
    mesh.update(calc_edges=True)
    for m in materials:
        mesh.materials.append(m)
    if ids is not None:
        mesh.polygons.foreach_set("material_index",np.ascontiguousarray(ids,dtype="i4").ravel())
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    return obj


def studio(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = 3
    s.cycles.glossy_bounces = 1
    s.cycles.diffuse_bounces = 2
    s.render.film_transparent = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.resolution_percentage = 100
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = .42
    s.world = bpy.data.worlds.new("Studio")
    s.world.color = (.42,.46,.49)
    cam = bpy.data.objects.new("Ortho", bpy.data.cameras.new("Ortho"))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.type = "ORTHO"
    cam.data.clip_start = .001
    cam.location = Vector(EYE)
    aim(cam,Vector((0,0,0)))
    assert np.allclose(np.asarray(cam.rotation_euler.to_matrix())[:,:2]*[1,-1],PROJECTION, atol=1e-6)
    center = Vector((0,.016,.08))
    softbox(s, "Key", (-.28,-.36,.52), 3.15, .46, center)
    softbox(s, "Fill", (.42,-.11,.31), 1.35, .29, center)
    softbox(s, "Rim", (.03,.39,.47), 2.7, .25, center)
    return s


def render(s, name, verts, path, quality, keep):
    pts = pixel(verts)
    low,high = pts.min(0), pts.max(0)
    mid = (low+high)/2
    size = np.ceil((high-low+20.)*quality).astype(int)
    main = ORIGIN + PROJECTION @ ((mid-MID)/SCALE)
    s.camera.location = Vector(EYE+main*.001)
    s.camera.data.ortho_scale = max(size)/(quality*SCALE)*.001
    s.render.resolution_x,s.render.resolution_y = map(int,size)
    print(name,"size",size,"center",mid,flush=True)
    file = path / (name+".png")
    if not (keep and file.exists()):
        s.render.filepath = str(file)
        bpy.ops.render.render(write_still=True)
    layer = Image.open(file).convert("RGBA")
    assert layer.size == tuple(size)
    return layer,mid,size/quality


def layers(source, path, samples, quality, reuse):
    s = studio(samples)
    result = {}
    for name in ("board","left","right","intake"):
        if name=="board":
            verts, faces, mats, ids = load_oem(source)
        else:
            mesh = trimesh.load_mesh(THERMAL/"assembled"/f"print-{name}.stl")
            assert mesh.is_volume
            verts,faces = mesh.vertices,mesh.faces
            mats = [material(name, "2FAFAC" if name=="intake" else "E58B55",.06,.39)]
            ids = None
        obj = assembly(s,name,verts,faces,mats,ids)
        result[name] = render(s,name,verts,path,quality,reuse)
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(data)
    return result


def place(pg, layer, opacity=1., edge=None, board=None):
    img,mid,size=layer
    corner=point(mid-size/2)
    im=img.resize(point(size),Image.Resampling.LANCZOS)
    mask=im.getchannel("A")
    rect=(*corner,corner[0]+im.width,corner[1]+im.height)
    if board is not None:
        covered=board.crop(rect)
        alpha=covered.point(lambda t:round(255*opacity-t*.40))
        mask=ImageChops.multiply(mask,alpha)
    if edge:
        outer = mask.filter(ImageFilter.MaxFilter(9))
        pen=ImageChops.subtract(outer,mask).filter(ImageFilter.GaussianBlur(.9))
        pg.paper.paste(edge, rect, pen.point(lambda t:round(t*.86)))
    pg.paper.paste(im,corner,mask)
    return corner,mask


def arrow(pg, coords, tint, width=20., repeated=True):
    # Smooth the station centerline in 3D before projecting the arrow to the page.
    path=np.asarray(coords)
    lengths=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    curve=PchipInterpolator(lengths,path)
    pts=pixel(curve(np.linspace(0.,lengths[-1],290)))
    dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    tips=[dist[-1]] if not repeated else [dist[-1]*.47,dist[-1]]
    last=min(np.searchsorted(dist,dist[-1]-width*1.52),len(pts)-1)
    for tone,border in (("#FFFFFF",5.),(tint,0.)):
        r=width/2+border
        pg.line(pts[:last+1],tone,r*2)
        pg.dot(pts[0],r,tone)
        for t in tips:
            j=min(len(pts)-1,np.searchsorted(dist,t))
            i=np.searchsorted(dist,max(0,t-width*2.43))
            vector=pts[j]-pts[i]
            vector/=np.linalg.norm(vector)
            normal=np.array([-vector[1],vector[0]])
            tip=pts[j]+vector*border*1.50
            base=pts[i]-vector*border
            left=base-normal*(width*1.38+1.6*border)
            right=base+normal*(width*1.38+1.6*border)
            pg.brush.polygon([point(tip),point(left),point(right)],fill=tone)


def callout(pg, anchor, via, x, y, heading, caption, tint):
    tip=pixel(anchor)
    pg.line([tip,*via],"#FFFFFF",7)
    pg.line([tip,*via],INK,2.8)
    pg.dot(tip,13,"white")
    pg.dot(tip,9,INK)
    pg.dot(tip,4,"white")
    pg.text(x,y,heading,45,tint,14)
    pg.text(x,y+62,caption,32,SUB,4)


def layout(assets, output):
    pg = Page(*SIZE)
    pg.shadow(1190,1287,986,160,46)
    board=Image.new("L",pg.paper.size,0)
    xy, mask=place(pg,assets["board"])
    board.paste(mask,xy)
    for k in ("left","right","intake"):
        place(pg,assets[k],.75,COOL if k=="intake" else WARM,board)

    pg.text(95,80,"B′   Jetson 냉각 덕트",66,INK,14)
    pg.text(95,157,"Jetson Orin Nano 개발 키트(P3766) 위에 흡기 덕트 1개와 배기 덕트 2개를 반투명으로 표시했습니다.",33,SUB,4)
    pg.line([(95,218),(2305,218)],RULE,2)
    for x,tint,label in [(1735,COOL,"차가운 공기"),(2045,WARM,"따뜻한 공기")]:
        pg.line([(x,101),(x+59,101)],tint,9)
        pg.brush.polygon([point((x+49,86)),point((x+74,101)),point((x+49,116))],fill=tint)
        pg.text(x+94,101,label,32,INK,6)

    # Arrows describe an assumed path through the vents, not a result from CFD.
    arrow(pg,[(-18,66,152),(-18,66,125),(-17,63,117.266),(-14,53,111.266),
              (-9,45,105.266),(-4,37,98.266),(-2,33.01,96)],COOL)
    for side,begin in [(-1,30.9),(1,26.9)]:
        path=[(side*x,y,z) for x,y,z in [(begin,33.01,80.366),(50,31,80.366),
              (63,25,79.26),(77,20.2,73.8),(91,19.65,72),(112,19.65,72),(136,19.65,72)]]
        arrow(pg,path,WARM)

    callout(pg,(-39,66,130),[(814,435),(418,435)],95,403,
            "등 쪽 흡기","위쪽 슬롯에서 팬으로",COOL)
    callout(pg,(9,42,88.266),[(1550,448),(1731,448)],1770,414,
            "Jetson 상단 팬","흡입구 지름 37 mm",INK)
    callout(pg,(-89,9,64),[(456,1178),(389,1178)],95,1148,
            "왼쪽 배기","옆면 슬롯 · -X",WARM)
    callout(pg,(94,33,83),[(2098,855),(2098,799)],1947,678,
            "오른쪽 배기","옆면 슬롯 · +X",WARM)

    pg.line([(95,1518),(2305,1518)],RULE,2)
    pg.line([(95,1518),(182,1518)],COOL,6)
    pg.text(95,1596,"설계 가정",37,INK,6)
    pg.text(355,1596,"팬이 위에서 공기를 받아 방열판 양옆으로 내보낸다고 가정했습니다. 양쪽에 통로가 8개씩 있습니다.",33,INK,4)
    pg.text(95,1668,"실측 필요",37,INK,6)
    pg.text(355,1668,"화살표는 형상으로 추정한 경로입니다. 덕트와 외피를 조립한 뒤 풍향과 유량, 부하별 온도를 측정해야 합니다.",33,SUB,4)
    pg.export(output)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path,help="Local NPZ from thermal/oem/build_cache.py")
    p.add_argument("--output",type=Path,default=HERE/"airflow.png")
    p.add_argument("--samples",type=int,default=20)
    p.add_argument("--scale",type=float,default=1.25)
    p.add_argument("--layers",type=Path,help="Optional intermediate PNG directory outside the project")
    p.add_argument("--reuse",action="store_true",help="Only for changes to labels, never after changing geometry")
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work=(a.layers or Path(tmp)).resolve()
        if work.is_relative_to(V5.parents[1]):
            p.error("Intermediate layers belong outside this project")
        work.mkdir(parents=True,exist_ok=True)
        layout(layers(a.source,work,a.samples,a.scale,a.reuse),a.output)


if __name__=="__main__":
    main()
