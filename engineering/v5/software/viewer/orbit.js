// The GLB stays immutable. Preview, offline playback and live command display
// all bind the same three-bone skeleton and use the same target angles.
import * as T from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {analyse,influence,turns} from './anatomy.js'
import {check} from './read-glb.js'
const rad=Math.PI/180
const vector=(...v)=>new T.Vector3(...v)
const zero=[0,0,0,0]
function groupName(name){
  const parts=(name||'').toLowerCase().split(/[^a-z가-힣]+/)
  if(parts.some(s=>['head','머리'].includes(s)))return 'head'
  if(parts.some(s=>['tail','꼬리'].includes(s)))return 'tail'
  if(parts.includes('body'))return 'body'
}
function bounded(p){
  return p.every(v=>Number.isFinite(v)&&v>=0&&v<=1)
}
function release(group){
  const seen=new Set()
  group.traverse(o=>{
    o.geometry?.dispose()
    for(const m of [o.material].flat())if(m&&!seen.has(m)){
      seen.add(m)
      for(const v of Object.values(m))if(v?.isTexture&&!seen.has(v)){
        seen.add(v);v.image?.close?.();v.dispose()
      }
      m.dispose()
    }
  })
}

export async function prepare(bytes){
  check(bytes)
  const manager=new T.LoadingManager()
  manager.setURLModifier(url=>{
    if(!url.startsWith('blob:'))throw Error('embedded textures only')
    return url
  })
  const source=(await new GLTFLoader(manager).parseAsync(bytes,'')).scene
  source.updateMatrixWorld(true)
  const bounds=new T.Box3(),raw=[],labels={},used=new Set()
  let vertexCount=0
  try{
    source.traverse(node=>{
      if(!node.isMesh)return
      let part
      for(let parent=node;parent&&!part;parent=parent.parent){
        part=groupName(parent.name)
        if(part&&!labels[part])labels[part]=parent.getWorldPosition(vector())
      }
      const geo=used.has(node.geometry)?node.geometry.clone():node.geometry
      used.add(node.geometry)
      raw.push({node,part,geo,world:node.matrixWorld.clone()})
      vertexCount+=geo.attributes.position.count
    })
    if(!raw.length||vertexCount>2000000)throw Error('mesh limit')
    // Some generators name an entire one-piece scan "Body" or "Head".
    // Only lock a named region when there are actually separate parts.
    const distinct=new Set(raw.map(r=>r.part))
    if(distinct.size===1){
      for(const r of raw)r.part=undefined
      for(const name of Object.keys(labels))delete labels[name]
    }else if(!distinct.has('head')||!distinct.has('tail')){
      for(const r of raw)if(r.part==='body')r.part=undefined
    }
    // Bake node transforms (including nested frames) into a common bind space.
    for(const {geo,world} of raw){
      if(world.determinant()<0){
        const index=geo.index?geo.index.array.slice():Uint32Array.from({length:geo.attributes.position.count},(_,i)=>i)
        for(let i=0;i<index.length;i+=3)[index[i+1],index[i+2]]=[index[i+2],index[i+1]]
        geo.setIndex(new T.BufferAttribute(index,1))
      }
      // GLBs can share accessors between primitive geometries. Do not mutate
      // the source position, normal or tangent accessor used by a sibling.
      for(const name of ['position','normal','tangent']){
        const a=geo.attributes[name]
        if(!a)continue
        const data=new Float32Array(a.count*a.itemSize)
        for(let i=0;i<a.count;i++)for(let j=0;j<a.itemSize;j++)data[i*a.itemSize+j]=a.getComponent(i,j)
        geo.setAttribute(name,new T.BufferAttribute(data,a.itemSize))
      }
      geo.applyMatrix4(world)
      if(!geo.attributes.normal)geo.computeVertexNormals()
      geo.computeBoundingBox()
      bounds.union(geo.boundingBox)
    }
    const size=bounds.getSize(vector()),span=Math.max(...size.toArray())
    if(!Number.isFinite(span)||span<=0||Math.min(...size.toArray())<span*.0001)
      throw Error('3D volume required')
    const center=bounds.getCenter(vector())
    const nodes={},samples=[],step=Math.max(1,Math.floor(vertexCount/42000))
    for(const [name,p] of Object.entries(labels)){
      const q=p.sub(bounds.min).divide(size).toArray()
      if(bounded(q))nodes[name]=q
    }
    // Mesh exporters often name objects but leave all origins at the same
    // point. Use those names for segmentation only, not as anatomical pivots.
    for(const k of ['head','tail']){
      if(!nodes[k])continue
      if(Object.keys(labels).some(j=>j!==k&&labels[j].distanceTo(labels[k])<.0001))delete nodes[k]
    }
    for(const {geo} of raw){
      const p=geo.attributes.position
      for(let i=0;i<p.count;i+=step){
        const point=vector().fromBufferAttribute(p,i).sub(bounds.min).divide(size).toArray()
        if(!point.every(Number.isFinite))throw Error('invalid geometry')
        samples.push(point.map(v=>Math.max(0,Math.min(1,v))))
      }
      geo.translate(-center.x,-center.y,-center.z)
      geo.scale(1/span,1/span,1/span)
    }
    const lengths=size.divideScalar(span).toArray()
    const guess=direction=>analyse(samples,lengths,nodes,direction)
    const pivot=new T.Group(),base=new T.Bone(),neck=new T.Bone(),tail=new T.Bone()
    base.add(neck,tail);pivot.add(base)
    const skeleton=new T.Skeleton([base,neck,tail])
    const parts=[]
    for(const {geo,node,part} of raw){
      const count=geo.attributes.position.count
      const index=new Uint8Array(count*4)
      for(let i=0;i<count;i++){index[i*4+1]=1;index[i*4+2]=2}
      geo.setAttribute('skinIndex',new T.BufferAttribute(index,4))
      geo.setAttribute('skinWeight',new T.BufferAttribute(new Uint8Array(count*4),4,true))
      const mesh=new T.SkinnedMesh(geo,node.material)
      mesh.bind(skeleton,new T.Matrix4())
      // A GLB may include many small material groups. Fixed camera framing
      // already bounds this dog, so do not recompute skinned bounds per draw.
      mesh.frustumCulled=false
      pivot.add(mesh)
      parts.push({mesh,part})
    }
    let config,automatic,stats,orientation=0
    function pose([pitch,roll,yaw,wag]){
      neck.rotation.set(pitch*rad,yaw*rad,-roll*rad,'YXZ')
      tail.rotation.y=config.tail?wag*rad:0
    }
    function fit(input=null){
      automatic=guess(input?.front)
      const {front,neck:n,tail:t,headSize,tailSize}=input||automatic
      if(!Object.hasOwn(turns,front)||!bounded(n)||t&&!bounded(t))throw Error('invalid pivots')
      config={front,neck:n.slice(),tail:t?.slice()||null,headSize,tailSize}
      const delta=turns[front]-orientation
      orientation=turns[front]
      const [w,h,l]=front.endsWith('x')?[lengths[2],lengths[1],lengths[0]]:lengths
      const local=a=>vector((a[0]-.5)*w,(a[1]-.5)*h,(a[2]-.5)*l)
      // Bind in local units. Global camera/group transforms must never become
      // part of the inverse rest matrices after an edit or a page change.
      neck.position.copy(local(n));tail.position.copy(local(t||[.5,.5,.5]))
      pose(zero)
      skeleton.boneInverses=[new T.Matrix4(),...([neck,tail].map(b=>new T.Matrix4().makeTranslation(
        -b.position.x,-b.position.y,-b.position.z)))]
      let a=0,b=0,fixed=0
      const weights=[0,0]
      for(const {mesh,part} of parts){
        const geo=mesh.geometry
        if(delta)geo.rotateY(delta)
        const p=geo.attributes.position,skin=geo.attributes.skinWeight
        for(let i=0;i<p.count;i++){
          influence(p.getX(i)/w+.5,p.getY(i)/h+.5,p.getZ(i)/l+.5,config,part,weights)
          const head=Math.round(weights[0]*255),end=Math.min(255-head,Math.round(weights[1]*255))
          const j=i*4
          skin.array[j]=255-head-end;skin.array[j+1]=head;skin.array[j+2]=end
          if(head>32)a++
          if(end>32)b++
          if(!head&&!end)fixed++
        }
        skin.needsUpdate=true
      }
      stats={head:a,tail:b,fixed,vertices:vertexCount,named:!!nodes.head&&!!nodes.tail,
        uncertain:automatic.uncertain||a<3||!fixed}
      pivot.updateMatrixWorld(true)
      return config
    }
    fit()
    return {pivot,parts,pose,fit,neck,tail,guess,get config(){return config},get stats(){return stats},
      dispose(){skeleton.dispose();release(pivot)}}
  }catch(e){release(source);throw e}
}

export async function create(canvas,bytes,override=null,current=()=>true){
  const model=await prepare(bytes)
  let renderer
  try{
    if(!current())throw Error("replaced")
    if(override)model.fit(override)
    renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true,powerPreference:'low-power'})
  }catch(e){model.dispose();throw e}
  const scene=new T.Scene(),camera=new T.OrthographicCamera(-1,1,1,-1,.01,15)
  const key=new T.DirectionalLight(0xfffbf2,2.06),rim=new T.DirectionalLight(0xe2f4ff,1.52)
  key.position.set(-2,4,3);rim.position.set(2,2,-4)
  scene.add(model.pivot,key,rim,new T.HemisphereLight(0xfffcf4,0xe0d7cb,1.74))
  const pins=new T.Group()
  for(const tint of [0xff8055,0x179e97]){
    const pin=new T.Mesh(new T.SphereGeometry(.024,16,12),new T.MeshBasicMaterial({color:tint,depthTest:false}))
    pin.renderOrder=99;pins.add(pin)
  }
  model.pivot.add(pins)
  const controls=new OrbitControls(camera,canvas)
  controls.enablePan=false
  controls.minZoom=.7;controls.maxZoom=3
  let width=0,height=0,mode='viewer',editing=false
  function draw(){
    const dpr=Math.min(devicePixelRatio||1,1.5,680/Math.max(canvas.clientWidth,canvas.clientHeight))
    const w=Math.round(canvas.clientWidth*dpr),h=Math.round(canvas.clientHeight*dpr)
    if(!w||!h||renderer.getContext().isContextLost())return
    if(width!==w||height!==h){
      width=w;height=h
      renderer.setSize(w,h,false)
      const r=.635*Math.max(1,h/w)
      camera.top=r;camera.bottom=-r;camera.left=-r*w/h;camera.right=r*w/h
      camera.updateProjectionMatrix()
    }
    pins.visible=editing
    pins.children[0].position.copy(model.neck.position)
    pins.children[1].position.copy(model.tail.position)
    pins.children[1].visible=!!model.config.tail
    renderer.render(scene,camera)
  }
  function reset(side=false){
    camera.zoom=1;camera.updateProjectionMatrix()
    camera.position.set(side?3:2.15,side?.05:.63,side?0:2.15)
    controls.target.set(0,0,0);controls.update()
    draw()
  }
  const ro=new ResizeObserver(draw)
  ro.observe(canvas);controls.addEventListener('change',draw)
  canvas.addEventListener('webglcontextrestored',draw)
  reset()
  return {
    get config(){return model.config},get stats(){return model.stats},
    guess:model.guess,
    fit(rig){model.fit(rig);draw()},
    reset,edit(on){editing=on;reset(on)},
    mode(next){
      if(next===mode)return
      mode=next
      controls.enabled=next==='viewer'
      editing=false
      model.pose(zero);reset()
    },
    paint(pose){model.pose(pose);draw()},
    dispose(){
      ro.disconnect();controls.dispose()
      canvas.removeEventListener('webglcontextrestored',draw)
      model.dispose()
      renderer.clear();renderer.dispose()
    }
  }
}
