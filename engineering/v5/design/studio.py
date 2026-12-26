"""Open the combined design in Blender 4.3. Select scene A/B and layer Cut / Inside / Print / Liner."""
from pathlib import Path
import sys,os
import bpy
from mathutils import Vector,Quaternion
from frame import *
from interfaces import modules_for
from animated_glb import assemble,linear,LABEL
from scipy.spatial.transform import Rotation
from geometry import triangles

OUT=ROOT/'outputs'
R2='--revision' in sys.argv
ECON=R2 or '--economy' in sys.argv
OEM='--oem' in sys.argv
if OEM:
    assert ECON
    sys.path.insert(0,str(ROOT/'thermal'))
    from insert_oem import add_jetson
    cache=Path(sys.argv[sys.argv.index('--oem')+1])
if ECON:
    from eco import modules_for
    OUT=ROOT/'economy'
path=OUT/('Maltese-E1.blend' if ECON else 'Maltese-V5.blend')
if R2:
    sys.path.insert(0,str(ROOT))
    from revision import assembly as integrated
    modules_for=integrated.modules_for
    OUT=ROOT/'revision'
    path=OUT/'E1-BP-R2.blend'
if OEM:
    path=Path(sys.argv[sys.argv.index('--output')+1]).resolve()
    if path.is_relative_to(ROOT.parents[1]):raise ValueError('Keep the local OEM assembly outside git')
colors={'frame':'455C76','board':'168578','battery':'E3A344','drive':'D76350','joint':'9266B8','wiring':'758799','optics':'344452','electronics':'3C86C4','mount':'8D81AC','felt':'D9CCB4'}
rt=bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
with (ROOT/'motion'/'greeting-poses.csv').open() as f:
    angles=np.array([[float(row[k+'_deg']) for k in ('yaw','pitch','roll','wag')] for row in csv.DictReader(f)])
if R2:
    sys.path.insert(0,str(ROOT/'software'))
    from drive.planner import calibration, plan, HZ
    # The nominal controller trajectory is replayed, without access to hardware.
    angles=np.array([f.degrees for f in plan(calibration(),'greet')])[:,[2,0,1,3]]
mats={};data={}
def new_mesh(key,m,color,origin):
    if key in data:return data[key]
    if color not in mats:
        mat=bpy.data.materials.new(color)
        mat.diffuse_color=(*linear('#'+colors.get(color,color)),1.)
        mat.roughness=.56
        mats[color]=mat
    tri=to_tri(m)
    b=bpy.data.meshes.new(key)
    b.from_pydata(((tri.vertices-origin)*.001).tolist(),[],tri.faces.tolist())
    b.update()
    if b.validate(verbose=False):raise ValueError('Invalid faces '+key)
    b.materials.append(mats[color])
    data[key]=b
    return b
def make(v):
    s=bpy.context.scene if R2 or v=='A' else bpy.data.scenes.new('B')
    s.name=v+('  •  M1 lower' if v=='A' else '  •  M1 upper')
    if ECON:s.name=v+'  •  E1 PWM'
    s.render.fps=24;s.frame_start=1;s.frame_end=168
    if R2:
        s.name='BP  •  R2 / E1 greeting'
        s.render.use_stamp_filename=False
        s.render.fps=HZ
        s.frame_end=len(angles)
    s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS'
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=12;s.cycles.use_denoising=True
    s.render.resolution_x=1024;s.render.resolution_y=1060;s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'
    s.render.film_transparent=True
    s.world=bpy.data.worlds.new(v+' studio')
    s.world.color=(.55,.6,.7)
    labels=['00  Motion','01  Frame','02  Equipment','03  Print mounts','04  Print cut','05  Print other half','06  Felt liner','07  Felt mounts','08  Studio']
    if ECON:labels.extend(['09  Print ducts','10  Liner ducts','11  Jetson'])
    col=[]
    for label in labels:
        c=bpy.data.collections.new(v+'  '+label);s.collection.children.link(c);col.append(c)
    nodes={}
    for k in origin:
        z=bpy.data.objects.new(v+' : '+k,None)
        col[0].objects.link(z);z.empty_display_type='PLAIN_AXES';z.empty_display_size=.005
        z.location=origin[k]*.001
        nodes[k]=z
        if k=='fixed':continue
        z.rotation_mode='QUATERNION'
        a=angles.copy()
        if k in ('tail','tail_input'):a[:,0]=angles[:,3];a[:,1:3]=0
        if k=='tail_link':a[:,:3]=0
        if k=='pinion_x':a[:,1]*=-4;a[:,2]=0
        if k=='pinion_y':a[:,2]*=-2
        if k=='yaw':a[:,1:3]=0
        if k=='pitch':a[:,2]=0
        if k=='upper':a[:,2]*=-1
        qs=Rotation.from_euler('ZXY',a[:,:3],degrees=True).as_quat()[:,[3,0,1,2]]
        for i,q in enumerate(qs):
            z.rotation_quaternion=q.tolist();z.keyframe_insert('rotation_quaternion',frame=i+1)
            if k in ('pinion_x','pinion_y','tail_link'):
                if k=='tail_link':
                    at=integrated.translation(angles[i,3])
                else:
                    parent=Rotation.from_euler('ZX',[angles[i,0],angles[i,1] if k=='pinion_y' else 0.],degrees=True)
                    at=PIVOT+parent.apply(origin[k]-PIVOT)
                z.location=at*.001;z.keyframe_insert('location',frame=i+1)
        for fc in z.animation_data.action.fcurves:
            for kp in fc.keyframe_points:kp.interpolation='LINEAR'
    def put(label,m,color,group,section,share=False):
        if m.is_empty():return
        mesh=new_mesh(('both' if share else v)+'/'+label,m,color,origin[group])
        o=bpy.data.objects.new(v+' : '+label,mesh);col[section].objects.link(o);o.parent=nodes[group];o.color=mesh.materials[0].diffuse_color
        return o
    if OEM:add_jetson(cache,v,col[11])
    for code,parts in modules_for(v).items():
      for n,p in parts.items():
        group={'Roll_Upper_pitch_disk':'upper','Roll_Lower_pitch_disk':'lower'}.get(n,p.group)
        if R2:group=integrated.group(p)
        if n=='Orin_Nano_P3766' and OEM:continue
        if ECON and n=='Orin_Nano_P3766':
            board_proxy=p.m
            continue  # A fitted proxy is added after the loop
        o=put(code+' / '+n,p.m,p.kind,group,1 if p.kind=='frame' else 2)
        o['module']=code
        o['part']=n
    if ECON:
        if not OEM:
            px,py,pz=(-46,-11,63.9) if v=='A' else (-46,-9,58.4)
            proxy=box(0,py+22,pz-4.9,103,90.87,12).m
            if R2:
                proxy=proxy ^ board_proxy
            put('P3766 board proxy',proxy,'board','fixed',11)
            put('P3766 heatsink proxy',box(-2,py+42.01,pz+7.1,57.8,39,22.766).m,'303B40','fixed',11)
            put('P3766 fan proxy',drill(-2,py+42.01,pz+29.866,18.5,.1).m,'151F24','fixed',11)
        for mode,layer in [('print',9),('felt',10)]:
            for n in ('intake','left','right'):
                key=mode+'-'+('A-' if v=='A' else '')+n
                m=solid(trimesh.load_mesh(ROOT/'thermal'/'assembled'/(key+'.stl')))
                put(key,m,'1CACA8' if n=='intake' else 'E17938','fixed',layer)
    for panel,k,m in print_parts:
        if ECON and panel=='04-back':m=load_m('print-body').trim_by_plane((0,1,0),-.5)
        group={'01':'head','02':'head','03':'fixed','04':'fixed','05':'tail'}[panel[:2]]
        if group=='tail':
            put(panel+' '+LABEL[k][0],m,LABEL[k][1][1:],group,4,True)
            continue
        for j,d in enumerate((-1,1)):
            tag=panel+' '+LABEL[k][0]+' '+str(j)
            part=m.trim_by_plane((d,0,0),0)
            put(tag,part,LABEL[k][1][1:],group,4+j,True)
    for mode in ('felt','print'):
        for part in ['head','tail']:
            key=mode+'-'+part+'-mount'
            put(key,load_m(key),'mount',part,3 if mode=='print' else 7,True)
        key=('B' if v=='BP' else v)+'-'+mode+'-pads'
        put(key,load_m(key),'mount','fixed',3 if mode=='print' else 7)
    for part in ['head','body','tail']:
        put('Liner '+part,load_m('felt-'+part),'felt','fixed' if part=='body' else part,6,True)
    views=[('Cut',{3,4}),('Inside',{3}),('Print',{3,4,5}),('Liner',{6,7})]
    if ECON:views=[('Cut',{3,4,9,11}),('Inside',{3,11}),('Cooling',{9,11}),('Board',{11}),('Print',{3,4,5,9,11}),('Liner',{6,7,10,11})]
    for idx,(title,show) in enumerate(views):
        layer=s.view_layers.new(title) if idx else s.view_layers[0]
        layer.name=title;layer.use=idx==0
        selection=[3,4,5,6,7]
        if ECON:selection+=[9,10,11]
        if title in ('Cooling','Board'):selection+=[1,2]
        for j in selection:
            layer.layer_collection.children[col[j].name].exclude=j not in show
    for i,xyz in enumerate(((.35,-.45,.55),(-.25,.2,.45),(.5,.2,.25))):
        light=bpy.data.lights.new(v+' area '+str(i),'AREA')
        light.energy=(6,6,2)[i];light.shape='DISK';light.size=.45
        o=bpy.data.objects.new(v+' light '+str(i),light);col[8].objects.link(o)
        o.location=xyz;o.rotation_euler=(Vector((0,0,.15))-o.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new(v+' camera');cam.type='ORTHO';cam.ortho_scale=.376
    cam.clip_start=.001
    o=bpy.data.objects.new(v+' camera',cam);col[8].objects.link(o);s.camera=o
    o.location=(.78,-.31,.345);o.rotation_euler=(Vector((0,-.005,.15))-o.location).to_track_quat('-Z','Y').to_euler()
    s.frame_set(1)
    s.render.filepath='//cut-'+v+'.png'
    print('Built',s.name,[len(layer.objects) for layer in s.view_layers],flush=True)
    return s
def load_m(key):
    if ECON and key.endswith('-body'):
        return solid(trimesh.load_mesh(ROOT/'thermal'/'assembled'/(key+'.stl')))
    return solid(trimesh.load_mesh(ROOT/'shell'/'assembled'/(key+'.stl')))
origin=dict(fixed=np.zeros(3),yaw=PIVOT,pitch=PIVOT,head=PIVOT,lower=PIVOT,upper=PIVOT+[0,0,24],tail=TAIL)
if R2:
    origin.update(pinion_x=np.array([0.,-62.,209.]),pinion_y=np.array([0.,-84.,207.]),
                  tail_input=integrated.INPUT,tail_link=np.zeros(3))
print_parts=[(panel,k,solid(tri)) for panel,k,tri in assemble()]
variants=['A','BP' if ECON else 'B']
if R2:
    variants=['BP']
    a=b=make('BP')
else:
    a=make('A');b=make(variants[1])
for area in bpy.context.screen.areas:
    if area.type!='VIEW_3D':continue
    space=area.spaces.active;space.clip_start=.0002;space.clip_end=100
    r=space.region_3d;r.view_distance=.48;r.view_location=Vector((0,0,.15));r.view_rotation=a.camera.rotation_euler.to_quaternion();r.view_perspective='ORTHO'
    space.shading.type='SOLID';space.shading.color_type='MATERIAL';space.shading.show_cavity=True
    space.overlay.show_overlays=False
bpy.context.window.scene=b if ECON else a
bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
for v,sc in zip(variants,sorted(bpy.data.scenes,key=lambda e:e.name)):
    assert sc.name.startswith(v) and len(sc.view_layers)==(6 if ECON else 4)
    bpy.context.window.scene=sc
    for ix in (range(len(angles)) if R2 else (0,35,54,76,122,167,168)):
        sc.frame_set(ix+1);bpy.context.view_layer.update()
        c=bpy.data.objects[v+' : head']
        yaw,pitch,roll,w=angles[ix]
        assert np.allclose(np.array(c.matrix_world)[:3,:3],Rotation.from_euler('ZXY',angles[ix,:3],degrees=True).as_matrix(),atol=1e-5)
        t=bpy.data.objects[v+' : tail']
        assert np.allclose(np.array(t.matrix_world)[:3,:3],Rotation.from_euler('z',w,degrees=True).as_matrix(),atol=1e-5)
        if R2:
            link=bpy.data.objects['BP : tail_link']
            assert np.allclose(np.array(link.matrix_world.translation)*1000,integrated.translation(w),atol=1e-5)
            for pinion,rot in [('pinion_x',[yaw,-4*pitch,0]),('pinion_y',[yaw,pitch,-2*roll])]:
                actual=np.array(bpy.data.objects['BP : '+pinion].matrix_world)
                expected=Rotation.from_euler('ZXY',rot,degrees=True).as_matrix()
                parent=Rotation.from_euler('ZX',[yaw,pitch if pinion=='pinion_y' else 0],degrees=True)
                centre=PIVOT+parent.apply(origin[pinion]-PIVOT)
                assert np.allclose(actual[:3,:3],expected,atol=1e-5)
                assert np.allclose(actual[:3,3]*1000,centre,atol=5e-5)
    sc.frame_set(1)
    if '--render' in sys.argv:
        sc.render.filepath=str(OUT/(('oem-cut-' if OEM else 'cut-')+v+'.png'))
        bpy.ops.render.render(scene=sc.name,layer='Cut',write_still=True)
print('V5 combined scenes and poses OK')
