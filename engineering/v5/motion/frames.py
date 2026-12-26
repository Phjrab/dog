"""Render nominal A and B assemblies, sharing the same scale, camera and lighting.

Run from the repository root with Python 3.11, bpy 4.3.0 and the V5 geometry
dependencies. No external assets. The optical and board shapes are the
model's clearance solids. No geometry is added to illustrate internals.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

import numpy as np
import bpy
from mathutils import Vector

V5 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V5 / "design"))
from frame import assembly

PALETTE = {
    "frame": "455C76", "board": "168578", "battery": "E3A344",
    "drive": "D76350", "joint": "9266B8", "wiring": "758799",
    "optics": "344452", "electronics": "3C86C4",
}


def color(hex_value):
    def decode(v):
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return (*(decode(v/255) for v in bytes.fromhex(hex_value)), 1)


def material(kind):
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    bs = nodes["Principled BSDF"]
    m.diffuse_color = color(PALETTE[kind])
    bs.inputs["Base Color"].default_value = m.diffuse_color
    bs.inputs["Metallic"].default_value = .14 if kind == "frame" else .035
    bs.inputs["Roughness"].default_value = .38
    bs.inputs["Specular IOR Level"].default_value = .22
    # Soft edge response on the actual CAD surfaces, no mesh modifications.
    bevel = nodes.new("ShaderNodeBevel")
    bevel.samples = 3
    bevel.inputs["Radius"].default_value = .00034
    m.node_tree.links.new(bevel.outputs["Normal"], bs.inputs["Normal"])
    return m


def geometry():
    # Convert world mm to Blender m exactly once.
    models = {}
    for variant in "AB":
        models[variant] = {}
        for part in assembly(variant).values():
            src = part.m.to_mesh64()
            verts = np.asarray(src.vert_properties[:, :3]) * .001
            faces = np.array(src.tri_verts)
            models[variant][part.name] = (verts, faces, part.kind)
    return models


def aim(obj, target):
    obj.rotation_euler = (target-obj.location).to_track_quat("-Z","Y").to_euler()


def softbox(scene, name, xyz, watts, diameter, target):
    bulb = bpy.data.lights.new(name, "AREA")
    bulb.shape = "DISK"
    bulb.size, bulb.energy = diameter, watts
    obj = bpy.data.objects.new(name, bulb)
    scene.collection.objects.link(obj)
    obj.location = xyz
    aim(obj, target)


def setup(models, pixels, samples, eye):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 3
    scene.cycles.glossy_bounces = 1
    scene.cycles.diffuse_bounces = 2
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_x = pixels
    scene.render.resolution_y = round(1.22*pixels)
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("Neutral studio")
    scene.world.color = (.365,.38,.395)
    camera = bpy.data.objects.new("Ortho", bpy.data.cameras.new("Ortho"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.clip_start = .001
    eye = Vector(eye).normalized()
    camera.location = eye
    aim(camera, Vector((0,0,0)))
    rot = camera.rotation_euler.to_matrix()
    vertices = np.vstack([v for model in models.values() for v,_,_ in model.values()])
    projected = vertices @ np.array(rot)
    lo, hi = projected.min(axis=0), projected.max(axis=0)
    extent = hi-lo
    span = max(extent[0]*scene.render.resolution_y/pixels, extent[1]) * 1.14
    mid = (lo+hi)/2
    mid[1] -= span*.01
    center = rot @ Vector(mid)
    camera.location = center + eye
    camera.data.ortho_scale = span

    softbox(scene, "Key", (-.31,-.43,.62), 3.4, .44, center)
    softbox(scene, "Fill", (.49,-.065,.37), 1.65, .43, center)
    softbox(scene, "Edge", (.06,.36,.54), 2.40, .30, center)

    # Shared white sweep with a rendered soft shadow below the assembly.
    bpy.ops.mesh.primitive_plane_add(size=4,location=(0,0,vertices[:,2].min()-.0001))
    catcher = bpy.context.object
    catcher.is_shadow_catcher = True
    scene.render.film_transparent = True
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rgba = nt.nodes.new("CompositorNodeRLayers")
    over = nt.nodes.new("CompositorNodeAlphaOver")
    over.inputs[0].default_value = 1.0
    over.inputs[1].default_value = (1,1,1,1)
    nt.links.new(rgba.outputs["Image"], over.inputs[2])
    target = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(over.outputs[0],target.inputs[0])
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=V5 / "outputs")
    parser.add_argument("--width", type=int, default=1200)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--eye", nargs=3, type=float, default=[1,-1,1])
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    source_id = hashlib.sha256((V5/"design/frame.py").read_bytes()).hexdigest()
    models = geometry()
    scene = setup(models, args.width, args.samples, args.eye)
    mats = {k: material(k) for k in PALETTE}
    for variant, model in models.items():
        objects = []
        for name,(vertices,faces,kind) in model.items():
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(vertices.tolist(), [], faces.tolist())
            mesh.update()
            obj = bpy.data.objects.new(name,mesh)
            scene.collection.objects.link(obj)
            mesh.materials.append(mats[kind])
            objects.append(obj)
        scene.render.filepath = str((args.out / f"frame-{variant}.png").resolve())
        bpy.ops.render.render(write_still=True)
        print("Rendered",variant,len(objects),"components")
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    print("Source",source_id)


if __name__=="__main__":
    main()
