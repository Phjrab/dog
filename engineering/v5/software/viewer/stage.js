// Two articulated models in one coordinate convention. Pose data are always
// target joint degrees, never PWM or a request to a device.
import * as T from 'three'
import {puppy} from './puppy.js'
const rad=Math.PI/180
function stage(canvas,height,center){
  const scene=new T.Scene()
  const camera=new T.OrthographicCamera(-2,2,2,-2,.01,60)
  const renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:'low-power'})
  renderer.setClearColor(0,0)
  const key=new T.DirectionalLight(0xfff8f0,1.78)
  key.position.set(-4,7,4)
  const fill=new T.DirectionalLight(0xfff4dd,1.55)
  fill.position.set(3,3,-4)
  scene.add(key,fill,new T.HemisphereLight(0xfffcff,0xf4dfd2,1.74))
  camera.position.set(0,center+1.6,10)
  camera.lookAt(0,center,0)
  let w=0,h=0
  function draw(){
    const ratio=Math.min(1.75,devicePixelRatio||1)
    const cw=Math.round(canvas.clientWidth*ratio),ch=Math.round(canvas.clientHeight*ratio)
    if(!cw||!ch||renderer.getContext().isContextLost())return
    if(w!==cw||h!==ch){
      w=cw;h=ch
      renderer.setSize(w,h,false)
      const r=height*.5*Math.max(1,1.08*h/w)
      camera.top=r;camera.bottom=-r;camera.left=-r*w/h;camera.right=r*w/h
      camera.updateProjectionMatrix()
    }
    renderer.render(scene,camera)
  }
  const ro=new ResizeObserver(draw)
  ro.observe(canvas)
  canvas.addEventListener('webglcontextrestored',draw)
  return {scene,draw,dispose(){
    ro.disconnect()
    canvas.removeEventListener('webglcontextrestored',draw)
    scene.traverse(obj=>{obj.geometry?.dispose();obj.material?.map?.dispose();obj.material?.dispose()})
    renderer.dispose()
  }}
}
export function dog(canvas){
  const view=stage(canvas,3.82,1.69),model=puppy(view.scene)
  return {paint(deg,mood,time,still){model.pose(deg,mood,time,still);view.draw()},
          coat(image){model.coat(image);view.draw()},dispose:view.dispose}
}

function rotation(y,p=0,r=0){
  return new T.Matrix4().makeRotationFromEuler(new T.Euler(p*rad,r*rad,y*rad,'ZXY'))
}
const xyz=(...n)=>new T.Vector3(...n)
function about(rot,q,target=q){
  return rot.setPosition(target.clone().sub(q.clone().applyMatrix4(rot)))
}
// CAD millimetres, right-handed Z up. Same independent transforms as revision/verify.py.
export function transforms([pitch,roll,yaw,wag]){
  const pivot=xyz(0,-62,189)
  const yawOnly=rotation(yaw),pitched=rotation(yaw,pitch)
  function pinion(rot,parent,q){
    return about(rot,q,q.clone().sub(pivot).applyMatrix4(parent).add(pivot))
  }
  return {
    fixed:new T.Matrix4(),
    head:about(rotation(yaw,pitch,roll),pivot),
    pinion_x:pinion(rotation(yaw,-4*pitch),yawOnly,xyz(0,-62,209)),
    pinion_y:pinion(rotation(yaw,pitch,-2*roll),pitched,xyz(0,-84,207)),
    yaw:about(yawOnly,pivot),pitch:about(pitched,pivot),
    tail:about(rotation(wag),xyz(52,124,58)),
    tail_input:about(rotation(wag),xyz(42,76,58)),
    tail_link:new T.Matrix4().makeTranslation(6*(1-Math.cos(wag*rad)),-6*Math.sin(wag*rad),0)
  }
}
function decode(src,ArrayType){
  return new ArrayType(Uint8Array.from(atob(src),c=>c.charCodeAt(0)).buffer)
}
export function robot(canvas,model){
  const view=stage(canvas,3.76,1.45)
  const pivot=new T.Group(),root=new T.Group()
  view.scene.add(pivot);pivot.add(root)
  pivot.rotation.y=-.78
  root.rotation.x=-Math.PI/2
  root.scale.setScalar(.01)
  const groups=model.groups.map(()=>{
    const g=new T.Group()
    g.matrixAutoUpdate=false
    root.add(g)
    return g
  })
  const shells=[]
  for(const b of model.bodies){
    const geo=new T.BufferGeometry()
    const nums=decode(b.vertices,Int16Array)
    geo.setAttribute('position',new T.Float32BufferAttribute(Float32Array.from(nums,n=>n*.01),3))
    geo.setIndex(new T.BufferAttribute(decode(b.indices,b.large?Uint32Array:Uint16Array),1))
    geo.computeVertexNormals()
    const color=new T.Color().setRGB(...b.rgb,T.SRGBColorSpace)
    const part=new T.Mesh(geo,new T.MeshStandardMaterial({color,roughness:.76,flatShading:b.layer!=='shell'}))
    groups[b.g].add(part)
    if(b.layer==='shell')shells.push(part)
    else if(b.name==='Eye_camera'){
      // Keep the camera model visible behind the opening in the face panel.
      part.material.color.set('#282631')
    }else part.userData.internal=true
  }
  return {paint(pose){
    const x=transforms(pose)
    groups.forEach((g,i)=>{g.matrix.copy(x[model.groups[i]]);g.matrixWorldNeedsUpdate=true})
    view.draw()
  }, shell(on){
    for(const part of shells)part.visible=on
    root.traverse(m=>{if(m.userData.internal)m.visible=!on})
    view.draw()
  },spin(delta){pivot.rotation.y=delta-.78;view.draw()},dispose:view.dispose}
}
