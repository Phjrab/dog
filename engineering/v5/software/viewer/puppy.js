// A small needle-felt dog. The paws are planted, the neck and tail each have
// their own pivot. Screen-only poses never enter the drive planner.
import * as T from 'three'

const rad=Math.PI/180,pi=Math.PI,clamp=x=>Math.max(0,Math.min(1,x))
const color=code=>new T.MeshStandardMaterial({color:code,roughness:.94})
function group(parent,x=0,y=0,z=0){
  const g=new T.Group()
  parent.add(g)
  g.position.set(x,y,z)
  return g
}
const sphere=new T.SphereGeometry(1,28,20)
function oval(parent,mat,x,y,z,a,b,c){
  const m=new T.Mesh(sphere,mat)
  parent.add(m)
  m.position.set(x,y,z);m.scale.set(a,b,c)
  return m
}
function cord(parent,mat,width,...points){
  const path=new T.CatmullRomCurve3(points.map(v=>new T.Vector3(...v)))
  const line=new T.Mesh(new T.TubeGeometry(path,16,width,7,false),mat)
  parent.add(line)
  return line
}
// Seeded tapered fibres, placed on the actual 3D surface. Colour variation
// and the darker undercoat are baked into vertices, so there is no texture fetch.
function fibers(mesh,density,len,seed){
  const p=[],n=[],c=[]
  function next(){seed=Math.imul(1664525,seed)+1013904223|0;return (seed>>>0)/4294967296}
  const a=mesh.scale.x,b=mesh.scale.y,d=mesh.scale.z
  for(let i=0;i<density;i++){
    const v=next()*2-1,t=next()*pi*2,r=Math.sqrt(1-v*v)
    const u=r*Math.cos(t),w=r*Math.sin(t)
    const l=len*(.4+.6*next()),k=.76+next()*.32,angle=next()*pi*2
    const dx=Math.cos(angle)*len*.24,dy=Math.sin(angle)*len*.24
    const normal=new T.Vector3(u/a,v/b,w/d).normalize()
    for(const side of [-1,1,0]){
      if(side)p.push(u+dx*side/a,v+dy*side/b,w-dx*side/d)
      else p.push(u+(u*.66+.45*(next()-.5))*l/a,v+(v*.55-.38)*l/b,w+(w*.6+.6*(next()-.5))*l/d)
      n.push(u,v,w)
      const f=k*(side?.92:1.10)*(.94+.06*normal.y)
      c.push(f,f,f)
    }
  }
  // The second winding keeps the same outward normal, including in silhouette.
  const triangles=[]
  for(let i=0;i<density*3;i+=3)triangles.push(i,i+1,i+2,i,i+2,i+1)
  const geo=new T.BufferGeometry()
  for(const [name,values] of [['position',p],['normal',n],['color',c]])
    geo.setAttribute(name,new T.Float32BufferAttribute(values,3))
  geo.setIndex(triangles)
  const mat=mesh.material.userData.fuzz
  mesh.add(new T.Mesh(geo,mat))
}
function wool(code){
  const mat=color(code),top=color(code)
  top.vertexColors=true
  mat.userData.fuzz=top
  return mat
}
function dye(mat,code){
  mat.color.set(code)
  mat.userData.fuzz.color.copy(mat.color)
}
function coatColors(img){
  const base=['#fff5dd','#e9d0aa','#fff9ea','#fff1d7','#f7e9d4']
  if(!img?.naturalWidth)return base
  // Extract approximate coat tones only from opaque pixels in the signed-in
  // portrait. No local image copy or analysis of the original photographs.
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=64
  const ctx=canvas.getContext('2d',{willReadFrequently:true})
  ctx.drawImage(img,0,0,64,64)
  const bytes=ctx.getImageData(0,0,64,64).data,sw=[]
  for(let i=0;i<bytes.length;i+=4){
    const [r,g,b,a]=bytes.subarray(i,i+4)
    if(a>222)sw.push([r,g,b,.299*r+.587*g+.114*b])
  }
  if(sw.length<120)return base
  sw.sort((a,b)=>a[3]-b[3])
  function tone(q){
    const idx=Math.floor(sw.length*q),span=Math.floor(sw.length*.045)
    const avg=[0,0,0]
    for(let j=idx-span;j<=idx+span;j++)for(let k=0;k<3;k++)avg[k]+=sw[j][k]
    return 'rgb('+avg.map((v,k)=>Math.min(255,Math.round(v/(2*span+1)*.94+17-k*2))).join(',')+')'
  }
  return [tone(.65),tone(.15),tone(.91),tone(.81),tone(.35)]
}
export function puppy(scene){
  const root=group(scene),trunk=group(root),joint=group(trunk),face=group(joint,0,.58,.23)
  const cream=wool('#fff5dd'),ear=wool('#e9d0aa'),light=wool('#fff9ea'),head=wool('#fff1d7'),saddle=wool('#f7e9d4')
  const espresso=color('#352423'),line=color('#4a3029'),leather=color('#2d736b')
  const iris=color('#231a1b'),black=color('#241e22'),pink=color('#ed8077'),white=new T.MeshBasicMaterial({color:0xfffdf3})
  iris.roughness=.26;black.roughness=.52
  const brass=new T.MeshStandardMaterial({color:0xf2ae4c,metalness:.33,roughness:.31})
  let seed=0
  function tuft(parent,mat,x,y,z,a,b,c,count=580,len=.071){
    const part=oval(parent,mat,x,y,z,a,b,c)
    fibers(part,count,len,++seed*781)
    return part
  }
  const belly=tuft(trunk,cream,0,.05,-.07,.675,.72,1.02,3600,.09)
  tuft(trunk,saddle,0,.19,-.28,.661,.63,.83,1650,.073)
  tuft(trunk,light,0,.14,.5,.64,.72,.65,1850,.077)
  oval(trunk,leather,0,.68,.54,.64,.16,.59)
  oval(trunk,brass,0,.575,1.114,.124,.139,.044)
  oval(trunk,leather,0,.587,1.156,.054,.06,.014)
  const limbs=[],eyes=[],ears=[]
  for(const side of [-1,1]){
    for(const front of [false,true]){
      const paw=group(root),leg=tuft(root,front?light:cream,0,0,0,.245,.45,.265,630,.043)
      tuft(paw,light,0,.191,.05,.273,.212,.34,570,.045)
      for(const s of [-1,1])oval(paw,light,s*.115,.155,.238,.135,.145,.17)
      limbs.push({paw,leg,front,side})
    }
  }
  const tail=group(trunk),plume=group(tail)
  const curls=[[0,0,0,.15],[.12,.10,-.24,.19],[.22,.22,-.4,.215],[.26,.4,-.49,.22],[.22,.61,-.52,.216],[.14,.77,-.5,.19],[.02,.86,-.4,.15],[-.09,.9,-.3,.115]]
  for(const [x,y,z,r] of curls)tuft(plume,y>.65?light:cream,x,y,z,r,r*1.15,r,530,.065)
  tuft(face,head,0,.025,0,.898,.827,.804,6000,.069)
  // Three small locks swept back from the crown.
  for(let i=-1;i<=1;i++){
    const curl=tuft(face,head,i*.15,.759,.06,.14,.155,.185,385,.056)
    curl.rotation.z=.6
  }
  for(const s of [-1,1]){
    const flap=group(face,s*.675,.398,-.035)
    const tip=tuft(flap,ear,.16*s,-.503,.045,.345,.62,.41,2600,.083)
    tip.rotation.z=s*.2
    tuft(flap,ear,.18*s,-.79,.109,.314,.347,.365,1130,.08)
    ears.push({s,flap})
    const cheek=tuft(face,head,s*.445,-.282,.32,.392,.345,.363,920,.062)
    cheek.rotation.z=-s*.09
    const eye=group(face,s*.362,.074,.735)
    eye.rotation.y=s*.31
    oval(eye,espresso,0,0,0,.139,.163,.085)
    oval(eye,iris,0,.013,.028,.123,.139,.082)
    oval(eye,white,-.038,.062,.105,.039,.042,.017)
    oval(eye,white,.04,-.04,.101,.014,.014,.009)
    const lid=cord(face,line,.020,[s*.247,.09,.787],[s*.36,.056,.762],[s*.471,.091,.696])
    eyes.push({eye,lid})
    tuft(face,light,s*.155,-.222,.702,.267,.219,.252,740,.033)
  }
  const mouth=group(face,0,-.365,.809)
  oval(mouth,line,0,0,0,.187,.147,.045)
  oval(mouth,pink,0,-.092,.044,.113,.144,.039)
  cord(mouth,color('#c86761'),.008,[0,-.087,.084],[0,-.127,.083],[0,-.15,.08])
  oval(face,black,0,-.124,.972,.165,.115,.098)
  oval(face,black,0,-.16,.976,.111,.106,.09)
  oval(face,color('#716264'),-.042,-.076,1.055,.052,.014,.013)
  const down=new T.Vector3(0,1,0),tmp=new T.Vector3(),start=new T.Vector3()
  const zero=[0,0,0,0]
  function pose(input,mood='idle',t=0,still=false){
    const [p,r,y,w]=input||zero
    const wave=still?0:Math.sin(t*2.5)
    const glad=['party','love','happy'].includes(mood),nap=mood==='nap',sleep=mood==='sleep'
    const rest=!input&&(nap||sleep),curl=rest&&sleep
    const bow=!input&&mood==='stretch'?(still?1:Math.sin(pi*clamp((t%8)/6))**2):0
    const breath=input||still?0:wave*.017
    const height=rest?.702+breath:1.04+breath-.13*bow
    root.rotation.y=rest?-1.0:-.73
    root.position.set(rest?.03:.048,0,-.17)
    trunk.position.set(0,height,0)
    trunk.rotation.x=.46*bow
    belly.scale.y=rest?.675:.72
    joint.position.set(0,rest?.03:.72,.61)
    joint.rotation.set(p*rad,y*rad,-r*rad,'YXZ')
    face.position.set(curl?.59:0,rest?.266:.58,.23)
    face.rotation.set(rest?.18:0,curl?1.98:.49,rest?-.16:0,'YXZ')
    tail.position.set(.27,.28,-.82)
    tail.rotation.y=w*rad
    plume.rotation.set(curl?.45:.1,curl?-1.35:0,curl?-1.07:-.23)
    if(!input){
      if(glad)tail.rotation.y=still?.25:.49*Math.sin(8*t)
      if(mood==='curious')joint.rotation.z=.282
      if(mood==='comfort')joint.rotation.set(.12,-.1,-.16,'YXZ')
      if(mood==='love')joint.rotation.z=-.18
      if(mood==='party'||mood==='happy')joint.rotation.x=-.075+.042*wave
      if(mood==='stretch')joint.rotation.x=-.32*bow
    }
    const blink=!still&&((t+1)%4.45)<.135
    for(const {eye,lid} of eyes){
      lid.visible=rest||blink||mood==='love'
      eye.visible=!lid.visible
      eye.scale.y=mood==='comfort'?.85:1
    }
    mouth.scale.y=rest?.13:mood==='comfort'?.26:glad?1.10:input?.76:.62
    for(const {s,flap} of ears){
      flap.rotation.z=s*(mood==='curious'&&s===1?.26:glad?.12:0)
      flap.rotation.x=rest?.2:0
    }
    for(const {leg,paw,front,side} of limbs){
      const z=front?.625:-.63
      const x=side*(front?.35:.418)
      paw.position.set(x,0,z+(front?(.12+bow*.735+(rest?.48:0)):(rest?.26:0)))
      start.set(x,0,z).applyQuaternion(trunk.quaternion).add(trunk.position)
      tmp.copy(start).sub(paw.position);tmp.y-=.185
      leg.position.copy(start).addScaledVector(tmp,-.5)
      leg.scale.y=tmp.length()*.61
      leg.quaternion.setFromUnitVectors(down,tmp.normalize())
    }
  }
  return {pose,coat(img){
    const colors=coatColors(img)
    const materials=[cream,ear,light,head,saddle]
    materials.forEach((w,i)=>dye(w,colors[i]))
  }}
}
