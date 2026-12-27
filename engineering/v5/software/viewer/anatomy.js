// A normalized, Y-up animal frame. Infer once per asset, never per motor frame.
// Coordinate convention after facing forward: +Z muzzle, +Y crown, X across.
export const turns={'+z':0,'+x':-Math.PI/2,'-z':Math.PI,'-x':Math.PI/2}
const clamp=(v,lo=0,hi=1)=>Math.min(hi,Math.max(lo,v))
function median(xs){
  xs.sort((a,b)=>a-b)
  return xs.length?xs[Math.floor(xs.length/2)]:.5
}
export function orient([x,y,z],front){
  switch(front){
    case '+x':return [1-z,y,x]
    case '-x':return [z,y,1-x]
    case '-z':return [1-x,y,1-z]
    default:return [x,y,z]
  }
}

export function analyse(points,size,nodes={},chosen){
  // Use occupied cells rather than raw vertex counts so dense eyes, whiskers
  // or tessellation seams don't outweigh the silhouette of the rest of the dog.
  const cells=new Map()
  for(const p of points){
    const id=Math.floor(p[0]*28)+30*(Math.floor(p[1]*40)+42*Math.floor(p[2]*40))
    if(!cells.has(id))cells.set(id,p)
  }
  const cloud=[...cells.values()]
  const crown=cloud.filter(p=>p[1]>.815)
  const high=crown.length>=4?crown:cloud
  const x=median(high.map(p=>p[0])),z=median(high.map(p=>p[2]))
  let dx=(x-.5)*size[0],dz=(z-.5)*size[2]
  if(nodes.head&&nodes.tail){
    dx=(nodes.head[0]-nodes.tail[0])*size[0]
    dz=(nodes.head[2]-nodes.tail[2])*size[2]
  }
  const front=chosen||(Math.abs(dx)>Math.abs(dz)?(dx<0?'-x':'+x'):(dz<0?'-z':'+z'))
  const oriented=cloud.map(p=>orient(p,front))
  const top=orient([x,1,z],front)
  const neck=nodes.head?orient(nodes.head,front):[
    clamp(top[0],.32,.68),clamp(median(oriented.filter(p=>p[2]>.59&&p[1]>.32).map(p=>p[1]))-.09,.45,.72),
    clamp(top[2]-.055,.53,.83)]
  let tail=nodes.tail?orient(nodes.tail,front):null
  if(!tail){
    // Trace the narrow appendage from the rear to the first broad rump section.
    // Stop short of the haunches when no separate tail is visible.
    const slices=Array.from({length:16},()=>[])
    for(const p of oriented){
      const i=Math.floor(p[2]*40)
      if(i<slices.length)slices[i].push(p)
    }
    let narrow=0,limit=0
    for(let i=0;i<slices.length;i++){
      const slice=slices[i]
      if(!slice.length)continue
      const xs=slice.map(p=>p[0])
      const broad=Math.max(...xs)-Math.min(...xs)>.34
      if(broad||median(slice.map(p=>p[1]))<.15)break
      narrow++
      limit=(i+1)/40
    }
    if(narrow>=3&&limit>=.075&&limit<.40&&oriented.some(p=>p[2]<limit&&p[1]>.24)){
      const pad=oriented.filter(p=>p[2]>=limit-.052&&p[2]<limit&&p[1]>.23)
      if(pad.length>=3)tail=[median(pad.map(p=>p[0])),clamp(median(pad.map(p=>p[1])),.25,.76),limit+.012]
    }
  }
  return {front,neck,tail,headSize:1,tailSize:1,
    uncertain:cloud.length<72||Math.hypot(dx,dz)<.092*Math.max(...size)}
}
function ease(t){const v=clamp(t);return v*v*(3-2*v)}

// A soft transition keeps a welded scan continuous at the pivot. Monotone
// thresholds keep ground-plane vertices out of the head and hind paws out of the tail.
export function influence(x,y,z,rig,part,output){
  const [nx,ny,nz]=rig.neck
  const h=rig.headSize,t=rig.tailSize
  let head=0,tail=0
  if(part==='head')head=1
  else if(part==='tail')tail=rig.tail?1:0
  else if(part!=='body'){
    const seam=(y-ny)+.47*(z-nz)+.19*(h-1)
    head=ease((seam+.085)/.16)*ease((z-nz+.32*h)/.17)*ease((y-.22)/.15)
    if(rig.tail&&head<1){
      const [tx,ty,tz]=rig.tail
      const reach=tz+.12*(t-1)
      const behind=ease((reach-z+.017)/.09)
      const high=ease((y-ty-.01)/.13)*ease((reach+.14*t-z)/.16)
      const side=ease((.34*t-Math.abs(x-tx))/.12)
      const low=ease((y-ty+.16*t)/.13)
      tail=(1-head)*side*Math.max(behind*low,high,behind*ease((reach-z-.05)/.1))
    }
  }
  output[0]=head;output[1]=tail
}
