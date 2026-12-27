'use strict'
// Keep a single loaded model and WebGL canvas when moving from the studio to
// the controller. The preview uses a read-only track and never starts a drive.
;(()=>{
  const replay=$('.mirror-foot a')
  const canvas=$('#avatar-canvas'),stage=$('#model-stage'),defaultHint=$('#rig-fallback').textContent
  let shown=null,owner='',applied='',editor,renderer,request,seq=0,playId=0,frame=0
  function library(){
    if(window.MomoRig)return Promise.resolve(MomoRig)
    if(!renderer)renderer=new Promise((ok,fail)=>{
      const script=document.createElement('script')
      script.src='/static/orbit.js'
      script.onload=()=>ok(window.MomoRig)
      script.onerror=()=>{renderer=null;fail(Error())}
      document.head.append(script)
    })
    return renderer
  }
  function stop(){
    playId++
    cancelAnimationFrame(frame);frame=0
    $('#rig-action').disabled=false
    text('#rig-play','움직여 보기')
    text('#rig-readout','이곳에서는 화면 속 강아지만 움직여요.')
    if(shown&&!$('#studio').hidden)shown.handle.paint([0,0,0,0])
  }
  function place(){
    if(!shown)return
    const studio=!$('#studio').hidden
    if(!studio){stop();editor.close()}
    const parent=studio?stage:$('#devices').hidden?$('#on-grass'):$('#at-bench')
    if(canvas.parentNode!==parent)parent.append(canvas)
    canvas.hidden=!studio
    shown.handle.mode(studio?'viewer':'mirror')
    if(studio)shown.handle.paint([0,0,0,0])
    window.dispatchEvent(new Event('momo-fitted'))
  }
  function clear(){
    seq++
    request?.abort();request=null
    stop()
    editor?.dispose();editor=null
    shown?.handle.dispose()
    shown=null;owner='';applied=''
    replay.hash=''
    stage.append(canvas)
    canvas.hidden=$('#rig-tools').hidden=$('#reset-view').hidden=true
    $('#model-stage img').hidden=$('#rig-fallback').hidden=false
    text('#avatar-mode','기본 말티즈 예시')
    text('#orbit-label','GLB를 불러와 회전할 수 있어요')
    text('#rig-fallback',defaultHint)
    window.dispatchEvent(new Event('momo-fitted'))
  }
  async function sync(info){
    const value=info?.revision||'',options=JSON.stringify(info?.rig||null)
    if(value===owner){
      if(shown&&applied!==options){
        stop();editor.reset(info.rig);applied=options
        window.dispatchEvent(new Event('momo-fitted'))
      }
      return
    }
    clear()
    if(!value||!data)return
    owner=value
    const version=seq,abort=new AbortController()
    request=abort
    text('#avatar-mode','관절 찾는 중')
    text('#orbit-label','강아지의 목과 꼬리를 살펴보고 있어요.')
    try{
      const [rig,res]=await Promise.all([library(),fetch('/api/avatar/model?v='+encodeURIComponent(value),
        {cache:'no-store',signal:abort.signal})])
      if(seq!==version)return
      if(res.status===401){clearSession();return}
      if(!res.ok)throw Error()
      const bytes=await res.arrayBuffer()
      if(seq!==version)return
      // Drop stale results before the renderer takes ownership of the canvas.
      const handle=await rig.create(canvas,bytes,info.rig,()=>seq===version)
      if(seq!==version){handle.dispose();return}
      shown={canvas,handle}
      replay.hash='mine'
      applied=options
      editor=MomoJoints($('#rig-controls'),handle,async config=>{
        const model=await api('avatar/rig',{revision:value,rig:config})
        if(!model||seq!==version)return
        applied=JSON.stringify(model.rig)
        if(job?.revision===value)job.rig=model.rig
        if(data?.avatar?.revision===value)data.avatar.rig=model.rig
        toast('이 강아지의 관절 설정을 저장했어요.')
      })
      text('#avatar-mode','내 강아지 · 3D')
      text('#orbit-label','드래그로 회전 · 두 손가락으로 확대')
      $('#model-stage img').hidden=$('#rig-fallback').hidden=true
      $('#rig-tools').hidden=$('#reset-view').hidden=false
      place()
    }catch(e){
      if(seq!==version)return
      text('#avatar-mode','모델 확인 필요')
      text('#orbit-label','이 모델을 움직일 수 없어요.')
      text('#rig-fallback','WebGL 2와 정적 삼각형 GLB 2.0 형식을 확인해 주세요. 동작 비교에는 기본 강아지가 표시됩니다.')
    }
  }
  on('#reset-view','click',()=>shown?.handle.reset())
  on('#rig-pair','click',()=>$('#open-pair').click())
  on('#rig-play','click',async()=>{
    if(frame){stop();return}
    if(!shown)return
    const operation=++playId
    const action=$('#rig-action').value
    const track=await api('rehearse/'+action)
    if(operation!==playId||!track||!shown||$('#studio').hidden)return
    const start=performance.now()
    $('#rig-action').disabled=true
    text('#rig-play','멈추기')
    function tick(now){
      if(operation!==playId)return
      const i=Math.max(0,Math.floor((now-start)*track.hz/1000))
      if(i>=track.poses.length){stop();return}
      const pose=track.poses[i]
      shown.handle.paint(pose)
      text('#rig-readout','화면 연습 · '+(i+1)+' / '+track.poses.length+' · '+
        pose.map((v,k)=>k===3&&!shown.handle.stats.tail?'꼬리 꺼짐':v.toFixed(1)+'°').join('  '))
      frame=requestAnimationFrame(tick)
    }
    frame=requestAnimationFrame(tick)
  })
  window.addEventListener('momo-page',place)
  window.addEventListener('momo-logout',clear)
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()})
  window.MomoPersonal={sync,current:()=>shown}
})()
