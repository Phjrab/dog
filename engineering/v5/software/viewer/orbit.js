// Bundled, self-hosted Three.js. A validated GLB enters as bytes, never as a URL.
import * as THREE from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'

export async function create(canvas,bytes) {
  const manager=new THREE.LoadingManager()
  manager.setURLModifier(url=>{
    if(!url.startsWith('blob:'+location.origin+'/'))throw new Error('embedded textures only')
    return url
  })
  const model=(await new GLTFLoader(manager).parseAsync(bytes,'')).scene
  const bounds=new THREE.Box3().setFromObject(model)
  const max=Math.max(...bounds.getSize(new THREE.Vector3()).toArray())
  if(!Number.isFinite(max)||max<=0)throw new Error('bounds')
  const pivot=new THREE.Group()
  pivot.scale.setScalar(1.9/max)
  pivot.position.copy(bounds.getCenter(new THREE.Vector3())).multiplyScalar(-1.9/max)
  pivot.add(model)
  const scene=new THREE.Scene()
  const camera=new THREE.PerspectiveCamera(37,1,.01,80)
  camera.position.set(1.7,.78,3.25)
  const renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:true})
  renderer.setPixelRatio(Math.min(devicePixelRatio,2))
  const key=new THREE.DirectionalLight(0xfffbf3,2.15)
  key.position.set(2,3,4)
  const rim=new THREE.DirectionalLight(0xe5f8ff,1.5)
  rim.position.set(-2,1,-3)
  scene.add(pivot,key,rim,new THREE.HemisphereLight(0xffffff,0xb7b2a6,1.8))
  const controls=new OrbitControls(camera,canvas)
  controls.minDistance=.65
  controls.maxDistance=9
  controls.enablePan=false
  const draw=()=>renderer.render(scene,camera)
  const resize=()=>{
    const w=canvas.clientWidth,h=canvas.clientHeight
    if(!w||!h)return
    renderer.setSize(w,h,false)
    camera.aspect=w/h
    camera.updateProjectionMatrix()
    draw()
  }
  controls.addEventListener('change',draw)
  controls.update()
  const observer=new ResizeObserver(resize)
  observer.observe(canvas)
  resize()
  return {
    reset(){controls.reset();draw()},
    dispose(){
      observer.disconnect()
      controls.dispose()
      model.traverse(o=>{
        o.geometry?.dispose()
        if(o.material){
          for(const m of [o.material].flat()){
            for(const v of Object.values(m)) if(v?.isTexture){v.image?.close?.();v.dispose()}
            m.dispose()
          }
        }
      })
      renderer.clear();renderer.dispose()
    }
  }
}
