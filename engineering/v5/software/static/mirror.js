'use strict'
;(()=>{
  const lawn=$('.landscape'),art=$('.landscape .painted-dog'),can=$('#companion')
  const care=$('#life-sheet'),greet=$('#try-greet'),reduced=matchMedia('(prefers-reduced-motion: reduce)')
  const key='momo-visuals-v1',prefs={emotions:true,rhythm:true,anniversary:true,still:reduced.matches}
  try{
    const stored=JSON.parse(localStorage.getItem(key))
    for(const option of Object.keys(prefs))if(typeof stored?.[option]==='boolean')prefs[option]=stored[option]
  }catch{}
  MomoLife.configure(prefs)
  let dog,robot,badDog=false,badRobot=false,loading=false,inside=false,serial=0,timer,controller
  let snap,when=0,lastRun='',raf,printed='',lastDraw=0,deadline,active=false
  const neutral=[0,0,0,0],isBusy=s=>['playing','starting','stopping'].includes(s?.phase)
  function page(){return data&&!document.hidden&&(!$('#today').hidden||!$('#devices').hidden)}
  const showingBench=()=>!$('#devices').hidden
  function setCoat(){
    if(!dog)return
    const img=data?.cover.revision!=='default'&&art.complete&&art.naturalWidth?art:null
    try{dog.coat(img)}catch{dog.coat(null)}
  }
  art.addEventListener('load',setCoat)
  function ensureRobot(){
    if(robot||loading||badRobot)return
    const ready=()=>{
      try{
        robot=MomoStage.robot($('#physical'),R2)
        robot.shell(!inside)
        paint()
      }catch{badRobot=true;paint()}
    }
    if(typeof R2!=='undefined')return ready()
    loading=true
    const script=document.createElement('script')
    script.src='/static/r2-model.js'
    script.onload=()=>{loading=false;if(page()&&showingBench())ready()}
    script.onerror=()=>{loading=false;badRobot=true;paint()}
    document.head.append(script)
  }
  function caption(value){
    if(value===printed)return
    text('#mirror-caption',value)
    printed=value
  }
  let lastPose=null
  function paint(){
    cancelAnimationFrame(raf)
    if(!active||!page())return
    const t=performance.now(),bench=showingBench()
    const onTime=t-when<=300
    const stream=snap?.phase==='playing'&&onTime&&!snap.stale
    const pose=MomoSample(snap,when,t)
    const scene=MomoLife.state(),animate=scene.key!=='idle'
    const moving=isBusy(snap)
    const stale=moving&&(!onTime||snap.stale)
    const source=snap?.mode==='usb'?'USB 명령':snap?.mode==='simulation'?'시뮬레이션':'화면 전용'
    const action=driveName[snap?.action]||'동작'
    const note=snap?.phase==='fault'?'제어 오류':stale?'동기화 지연':pose?action:
      moving?(snap.phase==='stopping'?'정지 중':'동작 준비'):snap?.result==='stopped'?'정지됨':'대기'
    const show=bench||((scene.preview||!prefs.still)&&(!!pose||(!moving&&animate)))
    const personal=window.MomoPersonal?.current()
    const fitted=personal&&(bench||!!pose)
    if(show&&!fitted&&!dog&&!badDog){
      try{dog=MomoStage.dog(can);setCoat()}catch{badDog=true}
    }
    if(bench)ensureRobot()
    const redraw=!!pose||lastPose!==neutral
    if(bench&&robot&&redraw)robot.paint(pose||neutral)
    if(bench&&robot)lastPose=pose||neutral
    const visible=!!(show&&(fitted||dog))
    can.hidden=!!fitted
    if(personal)personal.canvas.hidden=!(fitted&&visible)
    if(bench){
      const title=personal?'내 강아지 3D'+(personal.handle.stats.tail?'':' · 목만'):'화면 속 강아지'
      if($('#pair-dog').textContent!==title)text('#pair-dog',title)
    }
    lawn.classList.toggle('with-puppy',!!visible&&!bench)
    if(bench||moving||!animate)caption(source+(moving||stale||snap?.phase==='fault'?' · '+note:''))
    else caption((scene.preview?'미리보기 · ':'')+scene.label)
    const label=(!fitted&&badDog)||badRobot?'3D 표시 불가 · WebGL 2를 확인하세요.':note+(pose?' · 전송 각도 연결됨':'')
    if(bench&&$('#pair-caption').textContent!==label)text('#pair-caption',label)
    if(visible&&(!bench||redraw||!robot)){
      const expression=pose&&prefs.emotions&&!data.routines.quiet
      const mood=bench||moving?(expression&&snap.action==='pet'?'love':expression&&snap.action==='greet'?'happy':'idle'):scene.key
      // Hardware and the simulator always take precedence over an expressive pose.
      if(fitted)personal.handle.paint(pose||neutral)
      else dog.paint(pose||(bench||moving?neutral:null),mood,(t-scene.since)/1000,reduced.matches)
    }
    if(!bench&&!fitted&&badDog&&show)caption('3D 표시 불가 · 그림으로 보기')
    if(!care.hidden)for(const b of $$('#expressions button')){
      const selected=String(scene.preview&&b.dataset.life===scene.key)
      if(b.getAttribute('aria-pressed')!==selected)b.setAttribute('aria-pressed',selected)
    }
    if(stream||(!bench&&visible&&!moving&&!reduced.matches&&animate)){
      const loop=now=>{
        if(now-lastDraw<(stream?24:46)){raf=requestAnimationFrame(loop);return}
        lastDraw=now
        paint()
      }
      raf=requestAnimationFrame(loop)
    }
  }
  function status(state){
    const sim=state.mode==='simulation'
    greet.hidden=!sim
    $('#play-btn').hidden=sim
    greet.disabled=!state.manual&&!isBusy(state)
    text('#try-greet span',isBusy(state)?'동작 정지':'인사 연습')
    $('#try-greet use').setAttribute('href',isBusy(state)?'#pause':'#play')
    if(isBusy(state)||isBusy(snap)){
      if(!isBusy(state)||state.phase==='stopping'){
        // Discard a delayed response from before the stop acknowledgement.
        serial++
        controller?.abort()
        controller=null
        snap={mode:state.mode,phase:state.phase,result:state.result,samples:[]}
        MomoLife.endActivity()
        paint()
      }
      if(!controller)poll()
    }
  }
  function clear(){
    serial++
    active=false
    lastPose=null
    clearTimeout(timer);clearTimeout(deadline)
    controller?.abort();controller=null
    cancelAnimationFrame(raf)
    snap=undefined
    lawn.classList.remove('with-puppy')
  }
  async function poll(){
    if(!page()||!active||controller)return
    clearTimeout(timer)
    const id=++serial,start=performance.now()
    const abort=new AbortController()
    controller=abort
    const limit=setTimeout(()=>abort.abort(),380)
    try{
      const res=await fetch('/api/motion',{signal:abort.signal,cache:'no-store',headers:{'X-Maltese-UI':'1'}})
      if(id!==serial)return
      if(res.status===401){clearSession();return}
      if(!res.ok)throw Error()
      const packet=await res.json()
      if(id!==serial)return
      when=performance.now()
      if(when-start>300)throw Error()
      const changed=isBusy(packet)!==isBusy(snap)
      snap=packet
      if(changed&&!isBusy(snap))MomoLife.endActivity()
      if(packet.run&&packet.run!==lastRun&&packet.phase==='playing'&&!packet.stale){
        lastRun=packet.run
        MomoLife.activity(packet.action)
      }
      if(changed&&driveState?.phase!==packet.phase)readDrive()
    }catch{
      if(id!==serial)return
      snap={mode:'offline',phase:'offline',stale:true}
      MomoLife.endActivity()
    }finally{
      clearTimeout(limit)
      if(id===serial&&page()){
        controller=null
        paint()
        clearTimeout(deadline)
        if(isBusy(snap))deadline=setTimeout(paint,305)
        const gap=isBusy(snap)?73:snap?.mode==='offline'?1400:210
        timer=setTimeout(poll,Math.max(15,gap-(performance.now()-start)))
      }
    }
  }
  function changePage(){
    clear()
    if(!page())return
    active=true
    const parent=$(showingBench()?'#at-bench':'#on-grass')
    if(can.parentNode!==parent)parent.append(can)
    paint();poll()
  }
  function expand(open){
    care.hidden=!open
    $('#open-life').setAttribute('aria-expanded',open)
    if(!open)MomoLife.preview(null)
    else paint()
  }
  on('#open-life','click',()=>expand(care.hidden))
  on('#end-life','click',()=>expand(false))
  on('#open-pair','click',()=>{
    function focusPair(){
      $('.drive').scrollIntoView({block:'start'})
      $('#drive-title').focus({preventScroll:true})
    }
    window.addEventListener('momo-page',focusPair,{once:true})
    location.hash='devices'
  })
  on('#try-greet','click',async()=>{
    if(driveState?.mode!=='simulation'||greet.disabled)return
    const stop=isBusy(driveState)
    if(!stop&&!driveState.manual)return
    greet.disabled=true
    await readDrive(stop?{action:'stop'}:{simulate:true,ticket:driveState.ticket})
    poll()
  })
  on('#shell-toggle','click',e=>{
    inside=!inside
    robot?.shell(!inside)
    text('#shell-toggle',inside?'외관 보기':'내부 보기')
    $('#shell-toggle').setAttribute('aria-pressed',inside)
  })
  for(const option of MomoLife.choices){
    const b=document.createElement('button')
    b.dataset.life=option.key
    b.textContent=option.label
    b.onclick=()=>{
      if(isBusy(snap))return toast('동작이 끝난 뒤 표정을 골라 주세요.')
      MomoLife.preview(option.key)
    }
    $('#expressions').append(b)
  }
  for(const input of $$('#life-prefs input')){
    input.checked=prefs[input.name]
    input.onchange=()=>{
      prefs[input.name]=input.checked
      try{localStorage.setItem(key,JSON.stringify(prefs))}catch{}
      MomoLife.configure(prefs)
      MomoLife.preview(null);paint()
    }
  }
  window.addEventListener('momo-fitted',()=>{lastPose=null;paint()})
  window.addEventListener('momo-life',paint)
  window.addEventListener('momo-page',changePage)
  document.addEventListener('visibilitychange',changePage)
  window.addEventListener('pagehide',clear)
  window.addEventListener('pageshow',e=>{if(e.persisted)changePage()})
  window.addEventListener('momo-logout',()=>{
    clear()
    lastRun=''
    dog?.coat(null)
    expand(false)
  })
  window.MomoMirror={poll,status}
})()
