"""Animate the original V3 Maltese mesh as a V5 greeting. All rig angles are degrees."""
from __future__ import annotations

import argparse
import csv
import hashlib
import math
import tempfile
from pathlib import Path
from zipfile import ZipFile

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
SRC = ROOT / "artifacts/v3/Felt-Maltese-V3-CAD-and-Checks.zip"
BLEND = "felt-maltese-v3/appearance/felt-maltese-v3-tail-appearance.blend"
EXPECTED = "b4d8f2b550cfd53be251a5c93ee9377ad33e8b274f8a8c6fa5b758b065641cd3"
FPS, N = 24, 168
NECK, TAIL = (0, -62, 189), (52, 124, 58)
CUT_IN, CUT_OUT = 73, 121
LIMITS = (20, 10, 8, 15)
# Pauses and slightly overlapping rotations separate attention, curiosity, and nods.
YAW = [(0,0),(3,0),(21,19),(32,17),(54,-16),(68,-12),(79,5),(102,7),(117,17),(129,15),(146,18),(165,0),(168,0)]
PITCH = [(0,0),(4,0),(17,-8),(27,-7),(39,5),(48,-3),(57,-7),(73,-1),(96,-4),(110,4),(122,-8),(131,8),(141,-8),(153,-3),(166,0),(168,0)]
ROLL = [(0,0),(7,0),(25,7.8),(33,6),(50,-7.6),(61,-6),(70,-1),(96,1),(114,-7),(126,-6),(140,3),(151,4),(165,0),(168,0)]


def ramp(x):
    u = min(1, max(0, x))
    return u*u*u*(10 + u*(-15 + 6*u))


def eased(keys, frame):
    for (a, v), (b, w) in zip(keys, keys[1:]):
        if a <= frame <= b:
            return v + (w-v)*ramp((frame-a)/(b-a))
    raise IndexError(frame)


def angles(f):
    n = f-1
    env = ramp((n-4)/20)*ramp((164-n)/22)
    wag = env * 15 * math.sin(math.tau*(n-8)/16)
    return [eased(k,n) for k in (YAW,PITCH,ROLL)] + [wag]


def mm(v):
    return Vector(v)*.001


def open_source():
    with ZipFile(SRC) as z:
        content = z.read(BLEND)
    if hashlib.sha256(content).hexdigest() != EXPECTED:
        raise ValueError("Different V3 source. Verify origins and group names.")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "source.blend"
        source.write_bytes(content)
        bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False, load_ui=False)
    return bpy.context.scene


def material(name):
    return bpy.data.materials[name].node_tree.nodes.get("Principled BSDF")


def point_at(obj, location, target):
    obj.location = mm(location)
    obj.rotation_euler = (mm(target)-obj.location).to_track_quat("-Z", "Y").to_euler()


def set_stage(s):
    for obj in list(s.objects):
        if obj.type == "LIGHT":
            bpy.data.objects.remove(obj, do_unlink=True)
    def softbox(name, location, target, power, size, rgb):
        light = bpy.data.lights.new(name, "AREA")
        light.shape = "DISK"
        light.energy, light.size, light.color = power, size/1000, rgb
        obj = bpy.data.objects.new(name, light)
        s.collection.objects.link(obj)
        point_at(obj, location, target)
    softbox("Large window", (-355,-410,530), (0,-25,170), 15, 400, (1,.915,.82))
    softbox("Studio bounce", (360,-235,280), (0,-35,130), 3.6, 360, (.82,.90,1))
    softbox("Wool rim", (-80,310,490), (0,65,165), 12, 285, (.98,.96,1))
    softbox("Eye glint", (140,-410,420), (0,-120,240), 2.6, 105, (1,.97,.92))
    s.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.51,.65,.75,1)
    s.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .22
    material("Slate backdrop").inputs["Base Color"].default_value = (.218,.414,.383,1)
    material("Slate backdrop").inputs["Roughness"].default_value = .95
    material("Soft charcoal molded nose").inputs["Base Color"].default_value=(.027,.021,.017,1)
    material("Recessed wool overlap shadow").inputs["Base Color"].default_value=(.090,.053,.038,1)
    material("Brown glass eye").inputs["Roughness"].default_value=.125
    material("Brown glass eye").inputs["IOR"].default_value=1.60
    material("Ivory needle-felt wool").inputs["Sheen Weight"].default_value=.23
    material("Warm ivory ear wool").inputs["Sheen Weight"].default_value=.18
    s.objects["Seamless studio ground"].location.z = .00106
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = -1.17
    s.render.engine="CYCLES"
    s.cycles.use_denoising = True
    s.cycles.denoiser="OPENIMAGEDENOISE"
    s.cycles.max_bounces=2
    s.cycles.diffuse_bounces=1
    s.cycles.glossy_bounces=1
    s.cycles.transparent_max_bounces=2
    s.cycles.use_animated_seed=False
    s.render.use_persistent_data=True
    s.render.image_settings.file_format="PNG"
    s.render.image_settings.color_mode="RGB"
    s.render.image_settings.compression=15
    s.render.fps=FPS
    s.frame_start,s.frame_end=1,N
    s.render.filepath="//frames/"
    s.timeline_markers.clear()
    return s.camera


def cameras(cam, f):
    if CUT_IN <= f < CUT_OUT:
        eye, focus, width=(505,375,400),(44,106,98),.294
    else:
        eye, focus, width=(375,-633,295),(0,-11,149),.568
    point_at(cam, eye, focus)
    cam.data.type="ORTHO"
    cam.data.ortho_scale=width
    cam.data.clip_start=.01


def framekeys(s, cam):
    rigs = [s.objects[name] for name in ("yaw Z at 0,-62,189 mm", "pitch X", "roll Y", "Tail illustration pivot")]
    for rig in rigs:
        rig.animation_data_clear()
        rig.empty_display_size=.018
    rigs[3]["nominal_motion_degrees"]=15
    for name, f in (("01 · Welcome",1), ("02 · Wag",CUT_IN), ("03 · Nod",CUT_OUT)):
        s.timeline_markers.new(name,frame=f)
        cameras(cam,f)
        cam.keyframe_insert(data_path="location",frame=f)
        cam.keyframe_insert(data_path="rotation_euler",frame=f)
        cam.data.keyframe_insert(data_path="ortho_scale",frame=f)
    for obj in [cam,cam.data]:
        for fc in obj.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "CONSTANT"
    for f in range(1,N+2):
        for rig, i, degrees in zip(rigs,(2,0,1,2),angles(f)):
            rig.rotation_euler[i]=math.radians(degrees)
            rig.keyframe_insert(data_path="rotation_euler",index=i,frame=f)
    for rig in rigs:
        for fc in rig.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation="LINEAR"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            v = area.spaces.active
            v.overlay.show_overlays=False
            v.shading.type="SOLID"
            v.shading.color_type="MATERIAL"
            v.region_3d.view_perspective="CAMERA"
            v.region_3d.view_camera_zoom=2
            v.clip_start=.0005
    s.frame_set(1)
    return rigs


def audit(s, cam, rigs, write):
    nose = s.objects['Rounded triangular nose with soft edge']
    tail = s.objects['Soft tucked Maltese plume']
    if (nose.parent, tail.parent) != (rigs[2],rigs[3]):
        raise ValueError("Rig hierarchy lost")
    assert (rigs[0].matrix_world.translation-mm(NECK)).length < 1e-6
    assert (rigs[3].matrix_world.translation-mm(TAIL)).length < 1e-6
    def selected_point(mesh, goal):
        local=mesh.matrix_world.inverted()@mm(goal)
        return min(mesh.data.vertices,key=lambda v:(v.co-local).length)
    tip=selected_point(tail,(10,109,127))
    sample=[]
    for f in range(1,N+2):
        s.frame_set(f)
        a=[math.degrees(r.rotation_euler[i]) for r,i in zip(rigs,(2,0,1,2))]
        assert all(abs(x-y)<.0001 and abs(x)<limit+.001 for x,y,limit in zip(a,angles(f),LIMITS))
        front=nose.matrix_world.translation.copy()
        back=tail.matrix_world@tip.co
        projected=[]
        for v in [front,back]:
            p=world_to_camera_view(s,cam,v)
            projected.extend((p.x,1-p.y))
        sample.append([f,(f-1)/FPS,*a,*(front*1000),*(back*1000),*projected])
    for a,b in zip(sample[0][2:],sample[-1][2:]):
        assert abs(a-b)<.0001
    def span(idx,items):
        return max(r[idx] for r in items)-min(r[idx] for r in items)
    print('Nose and tail marker x travel mm',span(6,sample),span(9,sample))
    print('Horizontal sweep proportion', span(12,sample[:CUT_IN-1]), span(14,sample[CUT_IN-1:CUT_OUT-1]))
    assert span(6,sample)>30 and span(9,sample)>4
    if write:
        with (DIR/'greeting-poses.csv').open('w',newline='') as fh:
            w=csv.writer(fh,lineterminator="\n")
            w.writerow('frame time_s yaw_deg pitch_deg roll_deg wag_deg nose_x_mm nose_y_mm nose_z_mm tail_marker_x_mm tail_marker_y_mm tail_marker_z_mm nose_u nose_v tail_marker_u tail_marker_v'.split())
            w.writerows([[row[0],*(round(x,6) for x in row[1:])] for row in sample])
    s.frame_set(1)


def main():
    opt=argparse.ArgumentParser(description=__doc__)
    opt.add_argument("frames",type=Path)
    opt.add_argument("--width",type=int,default=960)
    opt.add_argument("--samples",type=int,default=6)
    opt.add_argument("--subset",type=int,nargs="+")
    opt.add_argument("--save",action="store_true")
    opt.add_argument("--resume",action="store_true")
    opt.add_argument("--device",choices=["CPU","METAL"],default="CPU")
    opt.add_argument("--texture-only",action="store_true")
    args=opt.parse_args()
    path=args.frames.resolve()
    path.mkdir(parents=True,exist_ok=True)
    s=open_source()
    cam=set_stage(s)
    if args.texture_only:
        for o in s.objects:
            if 'fibers' in o.name:
                o.hide_render=True
    tail_mat = s.objects['Soft tucked Maltese plume'].active_material.copy()
    tail_mat.name = 'Golden fleece'
    s.objects['Soft tucked Maltese plume'].active_material=tail_mat
    rampnode=next(n for n in tail_mat.node_tree.nodes if n.type=='VALTORGB')
    for el in rampnode.color_ramp.elements:
        r,g,b,a=el.color
        el.color=(r*.98, g*.86, b*.73, a)
    for key in ['Warm ivory ear wool','Ivory needle-felt wool','Golden fleece']:
        m=bpy.data.materials[key]
        rampnode=next(n for n in m.node_tree.nodes if n.type=='VALTORGB')
        el=rampnode.color_ramp.elements[0]
        r,g,b,a=el.color
        el.color=(r*.8, g*.8, b*.8, a)
        if key.startswith('Warm'):
            for el in rampnode.color_ramp.elements:
                r,g,b,a=el.color
                el.color=(r*.98, g*.91, b*.8, a)
    s.render.resolution_x=args.width
    s.render.resolution_y=args.width*2//3
    s.render.resolution_percentage=100
    s.cycles.samples=args.samples
    rigs=framekeys(s,cam)
    audit(s,cam,rigs,args.save)
    if args.device=="METAL":
        prefs=bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type="METAL"
        prefs.refresh_devices()
        for dev in prefs.devices:
            dev.use=dev.type=="METAL"
            print("GPU",dev.type,dev.name,dev.use)
        if not any(dev.use for dev in prefs.devices):
            raise ValueError("No enabled Metal device")
        s.cycles.device="GPU"
    if args.save:
        current_device=s.cycles.device
        s.cycles.device="CPU"
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(DIR/'Maltese-Greeting.blend'),compress=True,relative_remap=False)
        s.cycles.device=current_device
    if not args.subset:
        s.render.filepath=str(path)+"/"
        s.render.use_overwrite=not args.resume
        bpy.ops.render.render(animation=True)
        return
    for f in args.subset:
        fname=path/f'{f:04d}.png'
        if args.resume and fname.is_file():
            continue
        s.frame_set(f)
        s.render.filepath=str(fname)
        bpy.ops.render.render(write_still=True)
        print('READY',f,flush=True)


if __name__=="__main__":
    main()
