"""Build four static review scenes from reference meshes. Never save over the source."""
import argparse
from pathlib import Path

import bpy
from mathutils import Vector
from compare_v3 import load_inputs


def collection(name):
    return bpy.data.collections.new(name)


def colorize(obj, color):
    mat = bpy.data.materials.new(obj.name)
    mat.diffuse_color = (*color, 1)
    mat.roughness = 0.56
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    obj.color = mat.diffuse_color


def snapshot():
    load_inputs()
    data = {}
    for o in bpy.context.scene.objects:
        if o.name == "Subtle wool mouth":
            mesh = o.to_mesh()
        elif o.type == "MESH" and o.name != "Seamless studio ground":
            mesh = o.data
        else:
            continue
        verts = [tuple(o.matrix_world @ v.co) for v in mesh.vertices]
        data[o.name] = verts, [tuple(f.vertices) for f in mesh.polygons]
        if o.type == "CURVE":
            o.to_mesh_clear()
    return data


def build(out):
    reference = snapshot()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    outer = collection("01   외관 · V3")
    shell = collection("02   경질 외벽 · V3 Jetson")
    base = collection("03   저판 · 레일 · 트레이 · 덕트")
    tail = collection("04   꼬리 카세트 · V3")
    neck = collection("05   목 지지부 · V4")
    links = collection("06   피치 · 롤 · 카메라 · V2")
    head = collection("07   머리 공간 검토용 · V4")
    for name, (verts, faces) in reference.items():
        m = bpy.data.meshes.new(name)
        m.from_pydata(verts, [], faces)
        m.update()
        obj = bpy.data.objects.new(name, m)
        outer.objects.link(obj)
        dark = any(k in name.lower() for k in ("glazing", "glass", "nose", "aperture", "mouth"))
        c = (.83,.69,.49) if "ear" in name else (.94,.87,.72)
        colorize(obj, (.016,.012,.011) if dark else c)
        for face in m.polygons:
            face.use_smooth = True

    specs = {
        "jetson-skin": (shell, (.93,.25,.065)),
        "jetson-ducts": (base, (.075,.36,.49)), "jetson-base": (base, (.08,.13,.19)),
        "jetson-tray": (base, (.11,.58,.51)), "jetson-rail": (base, (.20,.26,.34)),
        "neck-tail": (tail, (.86,.4,.055)), "neck-head": (head, (.85,.80,.68)),
        "neck-camera": (links, (.055,.16,.18)), "neck-pitch": (links, (.96,.54,.10)),
        "neck-roll": (links, (.10,.55,.37)),
    }
    parts = sorted(out.glob("v4-*.stl"))
    if len(parts) != 15:
        raise ValueError("Run check_v4.py with --meshes first")
    for p in parts:
        c = (.06,.48,.42) if "Upright" in p.stem or "Yoke" in p.stem else (.29,.38,.48)
        if "YawStops" in p.stem:
            c = (1,.09,.035)
        elif "UpperRetainer" in p.stem or "BearingBarrel" in p.stem:
            c = (.93,.51,.105)
        specs[p.stem] = neck, c

    for stem, (group, color) in specs.items():
        result = bpy.ops.wm.stl_import(filepath=str(out / (stem+".stl")), global_scale=0.001,
                                       use_scene_unit=False)
        if "FINISHED" not in result:
            raise ValueError(stem)
        obj = bpy.context.object
        obj.name = stem
        group.objects.link(obj)
        for parent in list(obj.users_collection):
            if parent != group:
                parent.objects.unlink(obj)
        colorize(obj, color)

    first = bpy.context.scene
    views = [
        ("01  내부 기구", [base, tail, neck, links, head], (.40,-.64,.33), (0,0,.145), .425),
        ("02  외관과 외벽", [outer, shell], (.42,-.68,.34), (0,-.006,.145), .425),
        ("03  외관 기준", [outer], (.30,-.68,.29), (0,-.006,.145), .420),
        ("04  목 스토퍼", [neck], (.11,.12,.233), (0,-.062,.165), .117),
    ]
    for i, (name, groups, eye, target, scale) in enumerate(views):
        s = bpy.data.scenes.new(name) if i else first
        s.name = name
        s.unit_settings.system = "METRIC"
        s.unit_settings.length_unit = "MILLIMETERS"
        for g in groups:
            s.collection.children.link(g)
        camera = bpy.data.cameras.new(name)
        camera.type = "ORTHO"
        camera.ortho_scale = scale
        camera.clip_start = .001
        s.camera = bpy.data.objects.new("View "+name, camera)
        s.collection.objects.link(s.camera)
        s.camera.location = eye
        s.camera.rotation_euler = (Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        s.render.engine = "CYCLES"
        s.cycles.samples = 64
        s.cycles.use_denoising = True
        s.cycles.denoiser = "OPENIMAGEDENOISE"
        s.render.resolution_percentage = 100
        s.render.resolution_x, s.render.resolution_y = 720, 640
        s.render.image_settings.file_format = "PNG"
        s.render.film_transparent = False
        s.world = bpy.data.worlds.new(name)
        s.world.color = (.155,.196,.246)
        for j, (pos, power, size) in enumerate([((-.28,-.46,.62),6,.42), ((.53,.22,.47),5,.32),
                                                ((.25,-.54,.12),2,.45)]):
            light = bpy.data.lights.new(name + str(j),"AREA")
            light.energy, light.size = power, size
            o = bpy.data.objects.new(light.name,light)
            s.collection.objects.link(o)
            o.location = pos
            o.rotation_euler = (Vector((0,0,.15))-Vector(pos)).to_track_quat("-Z","Y").to_euler()
        s.render.filepath = "//review-" + str(i+1) + ".png"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                v = area.spaces.active
                v.clip_start = .0002
                v.clip_end = 20
                v.overlay.show_overlays = False
                v.shading.type = "SOLID"
                v.shading.color_type = "MATERIAL"
                v.shading.show_cavity = True
                v.shading.cavity_type = "WORLD"
                v.region_3d.view_location = (0,0,.145)
                v.region_3d.view_distance = .49
                v.region_3d.view_rotation = first.camera.rotation_euler.to_quaternion()
                v.region_3d.view_perspective = "CAMERA"
                v.region_3d.view_camera_zoom = 4
    bpy.context.view_layer.objects.active = None
    note = bpy.data.texts.new("검토 범위.txt")
    note.write("정적 형상 비교용. Scene 목록에서 01~04 선택. 단위 mm. 주황색은 V3 외벽, 빨강은 V4 스토퍼. "
               "관절 리깅, 섬유, 전장 실물, 체결구, 동작 검증 제외. V3 저판에는 V4 체결 구멍이 없습니다.")
    path = out / "Maltese-fit-review.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
    for s in bpy.data.scenes:
        print(s.name, "meshes", sum(o.type=="MESH" for o in s.objects), "camera", s.camera.name)
        bpy.ops.render.render(scene=s.name, write_still=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    build(parser.parse_args().out.resolve())
