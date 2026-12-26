'use strict'
// Render the same nominal transforms used in the combined CAD sweep. No service or device access.
const $=selector=>document.querySelector(selector)
const $$=selector=>Array.from(document.querySelectorAll(selector))
const views={
  cut:[[0,0,149],1.02,.22,365,'절개 · 목과 배터리, 꼬리의 위치'],
  body:[[0,0,142],1.10,.23,300,'내부 · 주황색 배기와 청록색 흡기 덕트'],
  head:[[0,-70,191],.32,.02,89,'목 · 노란 입력 기어와 청록색 출력 기어'],
  tail:[[42,100,62],1.02,-.97,90,'꼬리 · 두 크랭크와 연결봉의 평행 운동'],
  full:[[0,0,149],.66,.14,365,'외관 · 4색 인쇄용 패널']
}
const decode=(text,Type)=>new Type(Uint8Array.from(atob(text),c=>c.charCodeAt(0)).buffer)
const matrices=decode(R2.matrices,Float32Array)
const canvas=$('canvas'), range=$('input'), rows=$$('tbody tr')
let view='cut', yaw, tilt, zoom, animation=R2.actions.greet, frame=0, playing=false, origin, token, drag
let draw=()=>{}
function renderer(){
  const gl=canvas.getContext('webgl2',{antialias:true,alpha:true})
  if(!gl)throw new Error('WebGL 2')
  const program=gl.createProgram()
  function attach(type,source){
    const shader=gl.createShader(type)
    gl.shaderSource(shader,source)
    gl.compileShader(shader)
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(shader))
    gl.attachShader(program,shader)
  }
  attach(gl.VERTEX_SHADER,`#version 300 es
    layout(location=0) in vec3 point;
    uniform mat4 pose;
    uniform mat3 view;
    uniform vec3 center;
    uniform vec2 scale;
    out vec3 eye;
    out float side;
    void main(){
      vec3 world=(pose*vec4(point*0.01,1.)).xyz;
      side=world.x;
      eye=view*(world-center);
      gl_Position=vec4(eye.xy*scale,-eye.z/550.,1.);
    }`)
  attach(gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;
    in vec3 eye;
    in float side;
    uniform vec3 color;
    uniform bool slice;
    out vec4 pixel;
    void main(){
      vec3 n=normalize(cross(dFdx(eye),dFdy(eye)));
      if(slice && side>0.)discard;
      vec3 L=normalize(vec3(-.45,.85,.66));
      vec3 H=normalize(L+vec3(0.,0.,1.));
      float diffuse=.60+.40*max(0.,dot(n,L))+.07*n.y;
      float highlight=.12*pow(max(0.,dot(n,H)),25.);
      float rim=.08*pow(1.-max(0.,n.z),3.);
      pixel=vec4(color*diffuse+vec3(highlight+rim),1.);
    }`)
  gl.linkProgram(program)
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program))
  gl.useProgram(program)
  gl.enable(gl.DEPTH_TEST)
  const loc=name=>gl.getUniformLocation(program,name)
  const positions=loc('pose'),rgb=loc('color'),slice=loc('slice'),axes=loc('view'),center=loc('center'),scale=loc('scale')
  const parts=R2.bodies.map(b=>{
    const vao=gl.createVertexArray()
    gl.bindVertexArray(vao)
    const indices=decode(b.indices,b.large?Uint32Array:Uint16Array)
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer())
    gl.bufferData(gl.ARRAY_BUFFER,decode(b.vertices,Int16Array),gl.STATIC_DRAW)
    gl.enableVertexAttribArray(0)
    gl.vertexAttribPointer(0,3,gl.SHORT,false,0,0)
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer())
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,indices,gl.STATIC_DRAW)
    return {vao,count:indices.length,type:b.large?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT,
            layer:b.layer,g:b.g,rgb:b.rgb,name:b.name}
  })
  return ()=>{
    const width=canvas.clientWidth,height=canvas.clientHeight,d=Math.min(2,devicePixelRatio)
    const w=Math.round(width*d),h=Math.round(height*d)
    if(!w||!h)return
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
    gl.viewport(0,0,w,h)
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
    const a=Math.cos(yaw), b=Math.sin(yaw), c=Math.cos(tilt), s=Math.sin(tilt)
    gl.uniformMatrix3fv(axes,false,[a,-s*b,c*b, b,s*a,-c*a, 0,c,s])
    gl.uniform3fv(center,views[view][0])
    const size=zoom*2*Math.min(w,h)/views[view][3]
    gl.uniform2f(scale,size/w,size/h)
    for(const part of parts){
      const shell=part.layer==='shell'
      if(view==='full'&&!shell)continue
      if(view==='body'&&shell)continue
      if(view==='tail'&&part.layer!=='T1')continue
      if(view==='head'&&part.layer!=='H1')continue
      gl.bindVertexArray(part.vao)
      const offset=((animation.start+frame)*R2.groups.length+part.g)*16
      gl.uniformMatrix4fv(positions,false,matrices.subarray(offset,offset+16))
      gl.uniform3fv(rgb,part.rgb)
      gl.uniform1i(slice,view==='cut'&&shell&&!part.name.startsWith('05')?1:0)
      gl.drawElements(gl.TRIANGLES,part.count,part.type,0)
    }
  }
}
function selectView(name){
  view=name
  yaw=views[name][1];tilt=views[name][2];zoom=1
  $('#description').textContent=views[name][4]
  for(const b of $$('[data-view]'))b.setAttribute('aria-pressed',b.dataset.view===name)
  draw()
}
function show(i){
  const n=animation.frames.length
  frame=Math.max(0,Math.min(n-1,i))
  const vals=animation.frames[frame]
  range.max=n-1;range.value=frame
  rows.forEach((row,k)=>{
    row.cells[1].textContent=vals[k].toFixed(2)+'°'
    row.cells[2].textContent=vals[k+4]+' µs'
  })
  $('#time').textContent=(frame/50).toFixed(2)+'초'
  $('#count').textContent=(frame+1)+' / '+n+' 프레임'
  draw()
}
function pause(){
  cancelAnimationFrame(token)
  playing=false
  $('#play').textContent='재생'
}
function tick(now){
  if(!playing)return
  const next=Math.floor(Math.max(0,now-origin)*Number($('select').value)/20)
  if(next>=animation.frames.length){show(animation.frames.length-1);pause();return}
  if(next!==frame)show(next)
  token=requestAnimationFrame(tick)
}
function start(){
  if(frame===animation.frames.length-1)show(0)
  origin=performance.now()-frame*20/Number($('select').value)
  playing=true
  $('#play').textContent='일시정지'
  cancelAnimationFrame(token)
  token=requestAnimationFrame(tick)
}
function magnify(r){zoom=Math.max(.55,Math.min(3,zoom*r));draw()}
for(const b of $$('[data-view]'))b.onclick=()=>selectView(b.dataset.view)
for(const b of $$('[data-action]'))b.onclick=()=>{
  pause()
  for(const other of $$('[data-action]'))other.setAttribute('aria-pressed',other===b)
  animation=R2.actions[b.dataset.action]
  show(0)
  start()
}
$('#play').onclick=()=>playing?pause():start()
$('#prev').onclick=()=>{pause();show(frame-1)}
$('#next').onclick=()=>{pause();show(frame+1)}
$('select').onchange=()=>{if(playing)start()}
range.oninput=()=>{pause();show(Number(range.value))}
$('#reset').onclick=()=>selectView(view)
$('#in').onclick=()=>magnify(1.2)
$('#out').onclick=()=>magnify(1/1.2)
canvas.onwheel=e=>{e.preventDefault();magnify(Math.exp(-e.deltaY*.001))}
canvas.onpointerdown=e=>{
  if(drag)return
  canvas.setPointerCapture(e.pointerId)
  drag={x:e.clientX,y:e.clientY,yaw,tilt,id:e.pointerId}
}
canvas.onpointermove=e=>{
  if(drag?.id!==e.pointerId)return
  yaw=drag.yaw-(e.clientX-drag.x)*.008
  tilt=Math.max(-1.53,Math.min(1.53,drag.tilt+(e.clientY-drag.y)*.008))
  draw()
}
canvas.onlostpointercapture=e=>{if(drag?.id===e.pointerId)drag=null}
canvas.onkeydown=e=>{
  if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return
  e.preventDefault()
  yaw+=e.key==='ArrowLeft'?-.14:e.key==='ArrowRight'?.14:0
  tilt=Math.min(1.53,Math.max(-1.53,tilt+(e.key==='ArrowUp'?.14:e.key==='ArrowDown'?-.14:0)))
  draw()
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()})
canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();pause();$('#error').hidden=false})
canvas.addEventListener('webglcontextrestored',()=>{draw=renderer();$('#error').hidden=true;draw()})
try{draw=renderer()}catch(err){$('#error').hidden=false;console.error(err)}
new ResizeObserver(()=>draw()).observe(canvas)
selectView('cut')
show(0)
