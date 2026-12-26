"""Blender helper, consumes the locally tessellated STEP; no local paths saved in Blender."""
import numpy as np
import bpy
def add_jetson(cache,v,collection):
    with np.load(cache) as z:
        V,F,I,R=z['vertices'],z['faces'],z['solid'],z['rgba'].copy()
    assert len(np.unique(I))==1393
    delta={'BP':[-46,-9,58.4],'A':[-46,-11,63.9]}[v]
    neutral=np.all(R[:,:3]==(172,174,177),axis=1)
    # Neutral-colour parts have no colour on that face in the source data.
    for sn,rgb in [(275,(19,79,65)),(274,(42,51,54)),(269,(56,62,64)),(273,(41,45,49))]:
        R[(I==sn)&neutral,:3]=rgb
    mask=np.linalg.norm(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]),axis=1)>0
    palette,indices=np.unique(R[:,:3],axis=0,return_inverse=True)
    materials=[]
    for i,rgb in enumerate(palette):
        key='Jetson '+''.join('%02x'%v for v in rgb)
        mat=bpy.data.materials.get(key) or bpy.data.materials.new(key)
        srgb=rgb.astype('f')/255.
        mat.diffuse_color=(*np.where(srgb<.04045,srgb/12.92,((srgb+.055)/1.055)**2.4),1.)
        mat.roughness=.42
        materials.append(mat)
    total=0
    for name,choose in [('cooler',I==269),('fan',np.isin(I,[273,274])),('PCB',I==275),('base',I==1267),('components',~np.isin(I,[269,273,274,275,1267]))]:
        label='P3766 / '+name
        mesh=bpy.data.meshes.get(label)
        if mesh is None:
            sel=choose&mask
            idx,new=np.unique(F[sel].ravel(),return_inverse=True)
            xyz=V[idx].astype(np.float32)*.001
            mesh=bpy.data.meshes.new(label)
            mesh.vertices.add(len(xyz));mesh.vertices.foreach_set('co',xyz.ravel())
            mesh.loops.add(len(new));mesh.loops.foreach_set('vertex_index',new.astype(np.int32))
            mesh.polygons.add(len(new)//3);mesh.polygons.foreach_set('loop_start',np.arange(0,len(new),3,dtype=np.int32))
            for mat in materials:mesh.materials.append(mat)
            mesh.polygons.foreach_set('material_index',indices[sel].astype(np.int32))
            mesh.update()
            mesh.validate(verbose=False)
        obj=bpy.data.objects.new(v+' : '+label,mesh)
        collection.objects.link(obj)
        obj.location=np.array(delta)*.001
        obj['source']='NVIDIA P3766 P3768 SKU4 P3767 ENVELOPE'
        total+=len(mesh.polygons)
    assert total>785000,total
    print('OEM',v,total,'triangles',flush=True)
