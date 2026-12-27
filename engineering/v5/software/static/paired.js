'use strict'
// Local files stay in the tab. Only an explicit dashboard link reads a saved model. No motor commands.
;(()=>{
  const $=s=>document.querySelector(s)
  let dog,robot,personal,editor,token=0,sessionModel,monitor
  try{
    robot=MomoStage.robot($('#physical'),R2)
    if(!window.MomoRig)throw Error('missing GLB viewer')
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
    if(personal)personal.paint(row)
    else{
      if(!dog)dog=MomoStage.dog($('#companion'))
      dog.paint(row,'idle',i/50,true)
    }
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
  const sample=$('#sample-dog'),file=$('#dog-file'),canvas=$('#local-dog'),panel=$('#joint-preview')
  const hint=$('#dog-hint'),defaultHint=hint.textContent
  function release(){
    clearInterval(monitor);sessionModel=null
    editor?.dispose();personal?.dispose()
    editor=personal=null
    canvas.hidden=panel.hidden=true
    $('#companion').hidden=false
    $('#name-dog').textContent='화면 속 강아지'
  }
  function restore(message=defaultHint){
    token++;pause();release()
    hint.textContent=message
    draw(index)
  }
  async function load(get){
    const id=++token
    pause();release();hint.textContent='목과 꼬리를 찾고 있어요…'
    try{
      const {bytes,config,title,revision}=await get()
      if(id!==token)return
      const loaded=await MomoRig.create(canvas,bytes,config,()=>id===token)
      if(id!==token){loaded.dispose();return}
      personal=loaded
      canvas.hidden=panel.hidden=false;$('#companion').hidden=true
      $('#name-dog').textContent=title
      hint.textContent=revision?'저장된 강아지와 비교 중이에요. 여기서 조정한 내용은 이 창에만 적용돼요.':defaultHint
      editor=MomoJoints(panel,personal)
      if(revision){
        sessionModel=revision
        monitor=setInterval(async()=>{
          try{
            const r=await fetch('/api/avatar',{cache:'no-store'})
            if((!r.ok||(await r.json()).revision!==revision)&&id===token)restore('연결이나 모델이 바뀌었어요. 대시보드에서 다시 열어 주세요.')
          }catch{if(id===token)restore('연결을 확인해 주세요.')}
        },5000)
      }
      choose($('[data-action][aria-pressed=true]'),!matchMedia('(prefers-reduced-motion: reduce)').matches)
    }catch{
      if(id===token)restore('강아지 모델을 열 수 없어요. 정적 GLB 2.0 형식과 연결을 확인해 주세요.')
    }
  }
  $('#choose-glb').onclick=()=>file.click()
  file.onchange=()=>{
    const selected=file.files[0]
    file.value=''
    if(!selected)return
    if(selected.size>32*1024*1024){hint.textContent='32 MiB 이하 GLB를 선택해 주세요.';return}
    load(async()=>({bytes:await selected.arrayBuffer(),title:'내 강아지 3D'}))
  }
  $('#plain-dog').onclick=()=>restore()
  const mine=location.hash==='#mine'&&['http:','https:'].includes(location.protocol)
  const demo=window.MomoExample
  sample.hidden=!demo
  sample.onclick=()=>load(async()=>({bytes:Uint8Array.from(atob(demo),c=>c.charCodeAt(0)).buffer,title:'삼색 강아지 예시'}))
  choose($('[data-action=greet]'),!mine&&!demo&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
  if(mine)load(async()=>{
    const status=await fetch('/api/avatar',{cache:'no-store'})
    if(!status.ok)throw Error()
    const {revision,rig}=await status.json()
    if(!revision)throw Error()
    const r=await fetch('/api/avatar/model?v='+encodeURIComponent(revision),{cache:'no-store'})
    if(!r.ok)throw Error()
    return {bytes:await r.arrayBuffer(),config:rig,revision,title:'내 강아지 3D'}
  })
  else if(demo)sample.click()
  window.addEventListener('pagehide',()=>{if(sessionModel)restore()})
})()
