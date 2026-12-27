// Validate the exact browser bundle and geometry against the baked R2 reference.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const src=file=>fs.readFileSync('static/'+file+'.js','utf8')
const model=vm.runInNewContext(src('r2-model')+'\nR2')
const rig=vm.runInNewContext(src('stage')+'\nMomoStage',{console,atob,AbortController})
require('./static/sampling.js')
const matrix=Buffer.from(model.matrices,'base64')
const exact=JSON.parse(require('node:child_process').execFileSync('.venv/bin/python',['-B','-c',
  'from drive.planner import library,calibration; import json; print(json.dumps({k:[f.degrees for f in v] for k,v in library(calibration()).items()}))']))
let count=0,error=0
for(const [name,{start,frames}] of Object.entries(model.actions)){
  for(const [i,f] of frames.entries()){
    const angles=exact[name][i]
    assert.ok(angles.every((v,k)=>Math.abs(v-f[k])<.00051))
    const x=rig.transforms(angles)
    for(const [j,group] of model.groups.entries()){
      const values=x[group].elements
      for(let k=0;k<16;k++){
        const value=matrix.readFloatLE((((start+i)*model.groups.length+j)*16+k)*4)
        error=Math.max(error,Math.abs(values[k]-value))
        // Use the full Python input angles and allow for Float32 matrix serialization.
        assert.ok(Math.abs(values[k]-value)<.00001, name+' '+i+' '+group+' '+k)
      }
    }
    count++
  }
}
console.log(count,'CAD frames agree across',model.groups.length,'groups. Max component error',error)
const a={mode:'simulation',phase:'playing',now_ms:1110,samples:[[990,1,2,3,4],[1010,2,1,4,3]]}
for(const mode of ['simulation','usb']){
  const sample={...a,mode}
  assert.deepEqual(MomoSample(sample,300,300),[1.5,1.5,3.5,3.5])
  assert.deepEqual(MomoSample(sample,300,341),[2,1,4,3])
  assert.equal(MomoSample(sample,300,650),null)
}
for(const invalid of [{mode:'offline'},{phase:'idle'},{phase:'stopping'},{phase:'fault'},{stale:true},
   {now_ms:1200},{samples:[]},{samples:[[1030,5,0,0,0]]},{samples:[[1001,1,1,1,1],[991,1,1,1,1]]},
   {samples:[[1000,NaN,0,0,0]]}])assert.equal(MomoSample({...a,...invalid},300,300),null)
console.log('Pose interpolation and stale/invalid sample handling OK')
