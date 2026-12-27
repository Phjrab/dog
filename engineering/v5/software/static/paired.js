'use strict'
// Standalone viewer. No fetch, device access, session data or commands.
;(()=>{
  const $=s=>document.querySelector(s)
  let dog,robot
  try{
    robot=MomoStage.robot($('#physical'),R2)
    dog=MomoStage.dog($('#companion'))
  }catch{
    $('#failure').hidden=false
    document.querySelectorAll('input,select,button').forEach(e=>e.disabled=true)
    return
  }
  const slider=$('.transport input'),speed=$('select')
  let frames=[],index=0,raf=null,started=0,origin=0,shell=true
  function draw(i){
    const row=frames[i]
    index=i
    slider.value=i
    $('#stamp').value=(i+1)+' / '+frames.length
    document.querySelectorAll('meter').forEach((g,j)=>{
      g.value=row[j]
      g.previousElementSibling.textContent=row[j].toFixed(2)+'°'
    })
    robot.paint(row)
    dog.paint(row,'idle',i/50,true)
  }
  function pause(){
    cancelAnimationFrame(raf)
    raf=null
    $('#play').textContent=index===frames.length-1?'다시 보기':'재생'
  }
  function tick(t){
    const i=Math.min(frames.length-1,origin+Math.floor(Math.max(0,t-started)*Number(speed.value)/20))
    if(i!==index)draw(i)
    if(i===frames.length-1)pause()
    else raf=requestAnimationFrame(tick)
  }
  function play(){
    pause()
    if(index===frames.length-1)draw(0)
    origin=index
    started=performance.now()
    $('#play').textContent='일시정지'
    raf=requestAnimationFrame(tick)
  }
  function choose(button,run=true){
    pause()
    for(const b of document.querySelectorAll('[data-action]'))b.setAttribute('aria-pressed',button===b)
    frames=R2.actions[button.dataset.action].frames
    slider.max=frames.length-1
    draw(0)
    if(run)play()
  }
  for(const b of document.querySelectorAll('[data-action]'))b.onclick=()=>choose(b)
  $('#play').onclick=()=>raf===null?play():pause()
  speed.onchange=()=>{if(raf!==null)play()}
  slider.oninput=()=>{draw(Number(slider.value));pause()}
  $('#shell-toggle').onclick=e=>{
    shell=!shell
    robot.shell(shell)
    e.currentTarget.textContent=shell?'내부 보기':'외관 보기'
    e.currentTarget.setAttribute('aria-pressed',!shell)
  }
  const angle=$('#angle')
  angle.oninput=()=>robot.spin(Number(angle.value)*Math.PI/180)
  $('#front').onclick=()=>{angle.value=0;robot.spin(0)}
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()})
  robot.shell(true)
  choose($('[data-action=greet]'),!matchMedia('(prefers-reduced-motion: reduce)').matches)
})()
