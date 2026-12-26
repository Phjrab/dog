"""Generate the V5 module plate and the cover/adapter comparison from CAD.

Run with Python 3.11 + design/requirements.txt. Temporary RGBA layers are
local to this run unless --layers is specified for design review.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
import sys
import tempfile

import bpy
from mathutils import Vector
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
V5 = HERE.parents[1]
sys.path[:0] = [str(V5 / d) for d in ("design", "motion", "shell")]
from frames import aim, color, material, PALETTE, softbox
from interfaces import modules_for, H_PORT, T_PORT
from pack import LABEL, read_3mf
from plate import plate, compare, Layer

EYE = (1., -.62, .5)
JOINTS = {"H1": H_PORT, "T1": T_PORT}
SCALE = {"H1": 5.35, "C1": 5.35, "T1": 5.35, "dock": 5.35, "core": 2.35, "fit": 2.35, "skin": 2.35}


def covers():
    """Undo each slicer plate's recorded bed transform. Preserve each color solid."""
    folder = V5 / "shell"
    parts = []
    with (folder / "panels.csv").open() as data:
        for row in csv.DictReader(data):
            if row["variant"] != "print":
                continue
            shift = np.array([float(row[f"shift_{k}_mm"]) for k in "xyz"])
            angle = -math.radians(float(row["rotate_x_deg"]))
            a, b = math.cos(angle), math.sin(angle)
            R = np.array([[1,0,0], [0,a,-b], [0,b,a]])
            for idx, mesh in read_3mf(folder / "print" / (row["panel"]+".3mf")).items():
                name = LABEL[idx][0]
                parts.append((row["panel"] + name, (mesh.vertices - shift) @ R.T,
                              mesh.faces, name))
    return parts


def geometry():
    """Every render source is in the assembly coordinate system, in mm."""
    models = {}
    for mod, parts in modules_for("A").items():
        assert mod in JOINTS or mod == "C1"
        models[mod] = []
        for name, part in parts.items():
            mesh = part.m.to_mesh64()
            models[mod].append((name, np.array(mesh.vert_properties[:, :3]), np.array(mesh.tri_verts), part.kind))
    models["core"] = sum((models[k] for k in ("H1", "C1", "T1")), [])
    assert len({p[0] for p in models["core"]}) == len(models["core"])
    # Hidden on the rear face of the board. Reproject only these solids in the same camera.
    models["dock"] = [p for p in models["C1"] if p[0].startswith(("C1_tail_", "C1_shoe_"))]
    assert len(models["dock"]) == 9
    models["fit"] = []
    for name in ("A-print-pads", "print-head-mount", "print-tail-mount"):
        obj = trimesh.load_mesh(V5 / "shell" / "assembled" / (name+".stl"))
        assert obj.is_volume
        models["fit"].append((name, obj.vertices, obj.faces, "adapter"))
    models["skin"] = covers()
    return models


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
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("White studio")
    s.world.color = (.365, .38, .395)
    cam = bpy.data.objects.new("Ortho", bpy.data.cameras.new("Ortho"))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.type = "ORTHO"
    cam.data.clip_start = .001
    cam.location = Vector(EYE).normalized()
    aim(cam, Vector((0,0,0)))
    center = Vector((0,0,.132))
    softbox(s, "Key", (-.31,-.43,.62), 3.4, .44, center)
    softbox(s, "Fill", (.49,-.065,.37), 1.65, .43, center)
    softbox(s, "Edge", (.06,.36,.54), 2.4, .30, center)
    mats = {kind: material(kind) for kind in PALETTE}
    for name, hexcode in [*LABEL, ("adapter","#A07BBD")]:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bs = m.node_tree.nodes["Principled BSDF"]
        bs.inputs["Base Color"].default_value = color(hexcode.lstrip("#"))
        bs.inputs["Roughness"].default_value = .54 if name in ("Ivory","Buttercream") else .36
        mats[name] = m
    return s, mats


def render(camera_scene, mats, pieces, name, path, fidelity, inherit):
    scene = camera_scene
    camera = scene.camera
    r = np.array(camera.rotation_euler.to_matrix())
    projection = r[:, :2] * [1., -1.]
    cloud = np.vstack([p[1] for p in pieces]) @ projection
    low, high = cloud.min(axis=0), cloud.max(axis=0)
    mid = (low+high)/2
    scale = SCALE[name]
    w,h = np.ceil(((high-low)*scale+20)*fidelity).astype(int)
    print(name, len(pieces), w, h, "center", mid, flush=True)
    if not (inherit and path.is_file()):
        camera.location = Vector(EYE).normalized() + Vector(projection @ mid * .001)
        camera.data.ortho_scale = max(w,h) / (scale*fidelity) * .001
        scene.render.resolution_x = int(w)
        scene.render.resolution_y = int(h)
        objects = []
        for label, xyz, tri, kind in pieces:
            mesh = bpy.data.meshes.new(label)
            mesh.from_pydata((xyz*.001).tolist(), [], tri.tolist())
            mesh.update()
            obj = bpy.data.objects.new(label, mesh)
            scene.collection.objects.link(obj)
            mesh.materials.append(mats[kind])
            objects.append(obj)
        scene.render.filepath = str(path)
        scene.view_settings.view_transform = "AgX" if name == "skin" else "Standard"
        if name == "skin":
            scene.view_settings.look = "AgX - Medium High Contrast"
            scene.view_settings.exposure = .6
        bpy.ops.render.render(write_still=True)
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    return Layer(path, mid, projection, scale, fidelity, len(pieces), (w,h))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--samples", default=20, type=int)
    p.add_argument("--scale", default=1.18, type=float, help="Render only, e.g. 0.5 for drafts")
    p.add_argument("--out", type=Path, default=HERE)
    p.add_argument("--layers", type=Path, help="Retain isolated renders for typography review")
    p.add_argument("--reuse", action="store_true", help="Use existing layers only when CAD and settings are unchanged")
    a = p.parse_args()
    assert 0 < a.scale <= 3 and a.samples > 0
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder = (a.layers or Path(tmp)).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        scene, mats = studio(a.samples)
        images = {}
        for key, parts in geometry().items():
            images[key] = render(scene, mats, parts, key, folder / (key+".png"), a.scale, a.reuse)
        plate(a.out / "exploded.png", images, JOINTS)
        compare(a.out / "layers.png", images)


if __name__ == "__main__":
    main()
