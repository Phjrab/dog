"""Blender studio view of the printable geometry reconstructed from the five plates."""
from pathlib import Path
from math import radians
import csv

import bpy
import numpy as np
from mathutils import Vector
from pack import HERE, LABEL, read_3mf

def linear(rgb):
    srgb = [int(rgb[i:i+2],16)/255 for i in (1,3,5)]
    return tuple(v/12.92 if v<.04 else ((v+.055)/1.055)**2.4 for v in srgb)

def material(name, color, rough=.53):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*linear(color),1.)
    bs.inputs['Roughness'].default_value=rough
    m.diffuse_color=(*linear(color),1.)
    return m

def place(obj,eye,target):
    obj.location=Vector(eye)/1000.
    obj.rotation_euler=(Vector(target)/1000.-obj.location).to_track_quat('-Z','Y').to_euler()

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    with (HERE/'panels.csv').open() as f:
        plates={r['panel']:r for r in csv.DictReader(f) if r['variant']=='print'}
    materials=[material(k,c,.32 if i>=2 else .57) for i,(k,c) in enumerate(LABEL)]
    s.unit_settings.system='METRIC'
    s.unit_settings.length_unit='MILLIMETERS'
    parts=[]
    for panel,info in plates.items():
        for color,t in read_3mf(HERE/'print'/(panel+'.3mf')).items():
            shift=np.array([float(info['shift_'+axis+'_mm']) for axis in 'xyz'])
            angle=-radians(float(info['rotate_x_deg']))
            a,b=np.cos(angle),np.sin(angle)
            rot=np.array([[1,0,0],[0,a,-b],[0,b,a]])
            verts=(t.vertices-shift)@rot.T*.001
            mesh=bpy.data.meshes.new(panel+'-'+LABEL[color][0])
            mesh.from_pydata(verts.tolist(),[],t.faces.tolist())
            mesh.update()
            obj=bpy.data.objects.new(mesh.name,mesh)
            obj.data.materials.append(materials[color])
            s.collection.objects.link(obj)
            parts.append((obj,panel))
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0,0,.001))
    bpy.context.object.data.materials.append(material('Stage','#9FBAB6',.93))
    s.world=bpy.data.worlds.new('Studio')
    s.world.color=(.13,.165,.18)
    for label,pos,power,size,color in [('Window',(-360,-550,675),18,.55,(1,.93,.86)),('Sky',(560,-210,310),5,.46,(.85,.91,1)),('Rim',(185,430,610),12,.35,(1,.95,.81))]:
        l=bpy.data.lights.new(label,'AREA')
        l.energy=power
        l.shape='DISK'
        l.size=size
        l.color=color
        ob=bpy.data.objects.new(label,l)
        s.collection.objects.link(ob)
        place(ob,pos,(0,0,155))
    lens=bpy.data.cameras.new('Review')
    lens.type='ORTHO'
    lens.clip_start=.01
    cam=bpy.data.objects.new('Review',lens)
    s.collection.objects.link(cam)
    s.camera=cam
    s.render.engine='CYCLES'
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'
    s.render.threads_mode='FIXED'
    s.render.threads=4
    s.cycles.samples=18
    s.cycles.use_denoising=True
    s.cycles.denoiser='OPENIMAGEDENOISE'
    s.view_settings.look='AgX - Medium High Contrast'
    for label,eye,target,size,dims in [
        ('assembled',(365,-713,360),(0,-3,146),.392,(840,800)),
        ('rear',(620,630,360),(0,0,148),.392,(840,800)),
        ('exploded',(790,-450,455),(0,7,172),.592,(1100,860))]:
        lens.ortho_scale=size
        place(cam,eye,target)
        for obj,panel in parts:
            obj.location=(0.,0.,0.)
            if label=='exploded':
                obj.location={1:(0,-.081,.048),2:(0,.074,.048),3:(0,-.060,0),4:(0,.031,0),5:(.030,.117,.03)}[int(panel[:2])]
        s.render.resolution_x,s.render.resolution_y=dims
        s.render.filepath=str(HERE/(label+'.png'))
        bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    main()
