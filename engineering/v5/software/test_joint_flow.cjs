// One focused check of the photo-result path. No internet, board, browser,
// GPU, camera or serial output. The stand-in GLB has no pre-labelled parts.
const {readFileSync}=require('node:fs')
const {execFileSync}=require('node:child_process')
const assert=require('node:assert/strict')
const vm=require('node:vm')
const bundle=name=>readFileSync('static/'+name+'.js','utf8')
const rig=vm.runInThisContext(bundle('orbit')+'\nMomoRig')
const reference=vm.runInNewContext(bundle('r2-model')+'\nR2.actions')
const bytes=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.length)
async function verify(buffer,named,paths){
  const dog=await rig.prepare(bytes(buffer))
  assert.equal(dog.stats.named,named)
  assert(dog.stats.tail&&dog.stats.head&&dog.stats.fixed)
  if(!named){
    assert.equal(dog.config.front,'+z')
    for(const [name,pivot] of [['neck',[.502,.591,.709]],['tail',[.502,.436,.210]]])
      dog.config[name].forEach((v,i)=>assert(Math.abs(v-pivot[i])<.055))
  }
  const picks=[null,null,null]
  for(const {mesh} of dog.parts){
    const p=mesh.geometry.attributes.position,weights=mesh.geometry.attributes.skinWeight
    for(let i=0;i<p.count;i++){
      const v=dog.neck.position.clone().fromBufferAttribute(p,i)
      for(let k=0;k<3;k++)if(weights.getComponent(i,k)===1){
        const joint=[dog.pivot,dog.neck,dog.tail][k]
        const dist=v.distanceTo(joint.position)
        if(dist>(picks[k]?.dist||0))picks[k]={mesh,i,v,dist}
      }
    }
  }
  assert(picks.every(Boolean))
  let frames=0
  const extent=[0,0,0]
  for(const [name,poses] of Object.entries(paths)){
    assert.equal(poses.length,reference[name].frames.length)
    for(const [i,pose] of poses.entries()){
      const [pitch,roll,yaw,tail]=pose
      pose.forEach((angle,k)=>assert(Math.abs(angle-reference[name].frames[i][k])<.00051))
      dog.pose(pose)
      dog.pivot.updateMatrixWorld(true)
      const a=180/Math.PI
      const angles=[dog.neck.rotation.x*a,-dog.neck.rotation.z*a,dog.neck.rotation.y*a,dog.tail.rotation.y*a]
      angles.forEach((v,k)=>assert(Math.abs(v-pose[k])<1e-6))
      picks.forEach(({mesh,i,v},k)=>{
        const moved=mesh.applyBoneTransform(i,v.clone())
        const expected=v.clone()
        if(k){
          const joint=k===1?dog.neck:dog.tail
          expected.sub(joint.position).applyQuaternion(joint.quaternion).add(joint.position)
        }
        assert(moved.distanceTo(expected)<1e-6)
        const step=moved.distanceTo(v)
        if((!pitch&&!roll&&!yaw&&k===1)||(!tail&&k===2)||k===0)assert(step<1e-6)
        extent[k]=Math.max(step,extent[k])
      })
      frames++
    }
  }
  assert(extent[1]>.01&&extent[2]>.003)
  console.log(named?'named import':'two-photo mocked result',dog.stats,frames,'frames, displacements',extent)
  dog.dispose()
}
async function check(){
  const payload=execFileSync('.venv/bin/python',['-B','-c',`
import sys, json
from test_avatar_rig import AvatarRig
from drive.planner import ACTIONS
case=AvatarRig()
case.setUp()
try:
    case.test_simulated_multi_photo_reconstruction_replaces_import_atomically()
    revision=case.metadata()['revision']
    case.save(revision,None)
    state=case.call('state').json
    assert state['avatar']==dict(revision=revision,rig=None)
    paths={name:case.call('rehearse/'+name).json['poses'] for name in ACTIONS}
    sys.stdout.buffer.write(json.dumps(paths).encode()+b'\\n')
    sys.stdout.buffer.write(case.call('avatar/model?v='+revision).data)
finally:
    case.doCleanups()
`],{maxBuffer:8*1024*1024})
  const end=payload.indexOf(10)
  const paths=JSON.parse(payload.subarray(0,end).toString())
  const glb=payload.subarray(end+1)
  assert.deepEqual(glb,readFileSync('examples/Tricolor.glb'))
  await verify(glb,false,paths)
  await verify(readFileSync('../universal/Maltese-display.glb'),true,paths)
}
check().catch(e=>{console.error(e.message,e.stack?.slice(0,520));process.exitCode=1})
