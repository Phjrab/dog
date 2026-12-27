'use strict'
// History is deliberately local to this page. Never send album files to the chat endpoint.
let thread=[], recent=0, pinned=0, chat=true, chatVersion=0, speechReady=false
let mic=null, sensorTimer, expires=0
const film=$('#memory-film')
const nameFor=m=>m.duration?'동영상':m.photo?'사진':'메모'
const localDay=stamp=>{
  const d=new Date(stamp)
  return new Date(+d-d.getTimezoneOffset()*60000).toISOString().slice(0,10)
}
function resetChat(showGreeting=true){
  chatVersion++;thread=[];recent=0;pinned=0
  $('#ask').reset()
  $('#ask button').disabled=false
  $('#last-question').hidden=true
  text('#last-question','')
  window.speechSynthesis?.cancel()
  if(showGreeting&&data)reply(welcome(),0)
  if(data)chatControls()
}
function mode(isChat){
  chat=isChat
  $('#memory-tab').setAttribute('aria-pressed',!chat)
  $('#chat-tab').setAttribute('aria-pressed',chat)
  $('#ask input').placeholder=chat?'이야기를 들려주세요':'바다에 갔던 날 기억나?'
  $('#ask input').maxLength=chat?300:120
  $('#remember').hidden=chat
  $('#chat-options').hidden=!chat
  $('.chat-meta').hidden=!chat
  resetChat()
  if(!chat)reply('제목이나 설명에 쓴 낱말로 추억을 찾아볼까?',0)
}
on('#reset-talk','click',()=>resetChat())
on('#use-memory','change',()=>resetChat())
on('#memory-tab','click',()=>{if(data.routines.manual_only)location.hash='memories';else mode(false)})
on('#chat-tab','click',()=>{if(!chat)mode(true)})
window.addEventListener('momo-clear-talk',()=>resetChat(false))
window.addEventListener('momo-archive',({detail:old})=>{
  if(old.some(m=>!data.memories.some(n=>n.id===m.id&&n.note===m.note&&n.title===m.title&&n.day===m.day)))resetChat()
})
on('#ask','submit',async()=>{
  const q=$('#ask input').value.trim()
  if(!q)return
  if(!chat){await recall({query:q});$('#ask').reset();return}
  MomoLife.message(q)
  const version=++chatVersion
  $('#last-question').hidden=false
  text('#last-question',q)
  $('#ask button').disabled=true
  reply('잠깐 생각하고 있어…',0)
  try{
    const result=await api('talk',{text:q,history:thread,pin:pinned,recent,remember:$('#use-memory').checked})
    if(!result||!data||chatVersion!==version)return
    recent=result.id||0
    // Never pass quoted album material into the next free-response turn.
    thread=recent||result.engine==='search'?[]:[...thread,[q,result.reply]].slice(-2)
    reply(result.reply,recent)
    const engine={qwen:'Qwen3 · 로컬',basic:'기본 응답 · 로컬',search:'보관함 검색'}
    text('#model-state',engine[result.engine]+(recent?' · '+result.reason:''))
    if($('#ask input').value.trim()===q)$('#ask').reset()
  }catch(err){if(version===chatVersion)reply('잠시 뒤 다시 들려줄래?',0);throw err}
  finally{if(version===chatVersion)$('#ask button').disabled=false}
})
on('#retell','click',()=>{
  const m=shown
  modal.close()
  mode(true)
  pinned=recent=m.id
  $('#use-memory').checked=true
  chatControls()
  location.hash='today'
  reply('“'+m.title+'”에 대해 이야기할까?',m.id)
  requestAnimationFrame(()=>{
    $('#ask input').focus({preventScroll:true})
    $('.talk').scrollIntoView({block:'center'})
  })
})
on('#edit','click',()=>{
  endAlbum()
  const f=$('#change')
  for(const key of ['title','day','note'])f.elements[key].value=shown[key]
  dialog('change','추억 수정')
})
on('#change','submit',async()=>{
  await api('memories/'+shown.id+'/edit',Object.fromEntries(new FormData($('#change'))))
  modal.close()
  await refresh()
  toast('다음 대화부터 수정한 설명을 참고해요.')
})
on('#revoke-others','click',async()=>{
  if(!confirm('이 기기 외의 로그인과 자동화 키, 유료 그림 및 3D 생성 허용을 해제할까요?'))return
  await api('revoke-others',{})
  await refresh()
  toast('다른 연결을 해제했어요.')
})

// Capture only after a click. No browser speech recognition service.
async function stopMic(send){
  if(!mic)return
  const {stream,context,worklet,pcm,timer}=mic
  mic=null
  clearTimeout(timer)
  worklet.port.onmessage=null
  stream.getTracks().forEach(t=>t.stop())
  worklet.disconnect()
  await context.close()
  text('#mic','음성 입력')
  if(!send||!data)return
  $('#mic').disabled=true
  const version=chatVersion
  try{
    const bytes=new Blob(pcm,{type:'application/octet-stream'}).slice(0,480000,'application/octet-stream')
    const r=await api('transcribe',bytes)
    if(!r||!data||version!==chatVersion)return
    if(!r.text)return toast('목소리를 듣지 못했어요. 다시 시도해 주세요.')
    $('#ask input').value=r.text
    $('#ask input').focus()
    toast('문장을 확인하고 보내세요.')
  }finally{$('#mic').disabled=!speechReady}
}
on('#mic','click',async()=>{
  if(mic)return stopMic(true)
  if(!speechReady||!navigator.mediaDevices?.getUserMedia)return toast('HTTPS와 로컬 Whisper 설정을 확인하세요.')
  const generation=chatVersion
  const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true}})
  let context
  try{
    context=new AudioContext({sampleRate:16000})
    await context.audioWorklet.addModule('/static/pcm.js')
    if(!data||generation!==chatVersion||document.hidden||context.sampleRate!==16000)throw Error('음성 입력을 취소했어요.')
    const worklet=new AudioWorkletNode(context,'momo-input')
    const pcm=[]
    worklet.port.onmessage=e=>{if(pcm.length<1875)pcm.push(e.data)}
    context.createMediaStreamSource(stream).connect(worklet).connect(context.destination)
    await context.resume()
    mic={stream,context,worklet,pcm,timer:setTimeout(()=>stopMic(true).catch(e=>toast(e.message)),15000)}
    text('#mic','녹음 끝내기')
  }catch(err){stream.getTracks().forEach(t=>t.stop());context?.close();throw err}
})

// Sequential requests bound peak decoder memory and let individual uploads fail independently.
let selected=[], uploading=false
function releasePhotos(){
  for(const m of selected)URL.revokeObjectURL(m.url)
  selected=[]
  $('#file-preview').replaceChildren()
}
function paintFiles(){
  const pane=$('#file-preview')
  pane.replaceChildren()
  text('#file-label',selected.length?'파일 더하기 · 현재 '+selected.length+'개':'사진과 영상 여러 개 선택')
  for(const m of selected){
    const row=node('div','','attachment')
    const media=node(m.video?'video':'img','')
    media.src=m.url
    if(m.video){media.muted=true;media.preload='metadata'}
    const notes=node('div','')
    notes.append(node('small',m.error||m.file.name))
    const input=node('input','')
    input.value=m.note;input.maxLength=480;input.placeholder='이 파일만의 설명'
    input.setAttribute('aria-label',m.file.name+' 설명')
    input.oninput=()=>m.note=input.value
    const remove=node('button','×','plain')
    remove.type='button'
    remove.setAttribute('aria-label',m.file.name+' 제외')
    remove.onclick=()=>{
      if(uploading)return
      URL.revokeObjectURL(m.url)
      selected=selected.filter(s=>s!==m);paintFiles()
    }
    notes.append(input)
    row.append(media,notes,remove);pane.append(row)
  }
}
function openUpload(annual=false){
  releasePhotos()
  $('#upload').reset()
  $('#upload-meter').hidden=true
  paintFiles()
  const form=$('#upload')
  form.elements.anniversary.checked=annual
  if(annual)form.elements.day.value=data.routines.today
  updateUpload()
  dialog('upload',annual?'기념일 추가':'추억 추가')
  if(annual)form.elements.title.focus()
}
function updateUpload(){
  const f=$('#upload'),annual=f.elements.anniversary.checked
  f.elements.day.required=annual
  f.elements.title.placeholder=annual?'예) 우리가 처음 만난 날':'비워 두면 날짜와 종류로 정리해요'
  text('#day-tip',annual?'매년 이 날을 기념해요. 여러 파일 중 처음 저장한 한 개를 표시해요. 2월 29일은 평년에 28일로 표시해요.':'비워 두면 촬영일, 파일 수정일, 등록일 순으로 정리해요.')
  text('#upload .primary',annual?'기념일 저장':'추억 저장')
}
on('#upload [name=anniversary]','change',updateUpload)
$$('[data-add]').forEach(b=>b.onclick=()=>openUpload(b.dataset.add==='annual'))
on('#upload [name=photo]','change',e=>{
  const files=Array.from(e.target.files);e.target.value=''
  for(const file of files){
    if(selected.length>=30){toast('한 번에 30개까지 추가할 수 있어요.');break}
    const video=file.type.startsWith('video/')||/\.(mov|mp4|webm)$/i.test(file.name)
    if(video&&!data.movie_upload){toast('영상 등록에는 Jetson의 FFmpeg가 필요해요.');continue}
    if(file.size>(video?64:8)*1048576){toast('사진은 8 MiB, 영상은 64 MiB 이내로 골라주세요.');continue}
    selected.push({file,video,url:URL.createObjectURL(file),note:''})
  }
  paintFiles()
})
on('#upload','submit',async()=>{
  if(uploading)return
  const form=$('#upload'),items=selected.length?[...selected]:[null]
  const {title,day,note}=Object.fromEntries(new FormData(form))
  const annual=form.elements.anniversary.checked, favorite=form.elements.favorite.checked
  if(!selected.length&&!note.trim()&&!(annual&&title.trim()))return toast(annual?'기념일 이름을 입력해 주세요.':'사진이나 영상, 설명을 추가하세요.')
  const meter=$('#upload-meter')
  meter.max=items.length;meter.value=0;meter.hidden=false
  let saved=0,duplicates=0
  uploading=true
  modal.oncancel=e=>e.preventDefault()
  const inputs=$$('#upload input,#upload textarea,#upload button,#close-dialog')
  inputs.forEach(b=>b.disabled=true)
  try{
    for(const [i,m] of items.entries()){
      if(!data||!modal.open)break
      const body=new FormData()
      const suffix=title.trim()&&items.length>1?' · '+(i+1):''
      body.set('title',title.trim().slice(0,56-suffix.length)+suffix)
      body.set('day',day)
      if(annual&&!saved)body.set('anniversary','1')
      if(favorite)body.set('favorite','1')
      body.set('note',[note.trim(),m?.note?.trim()].filter(Boolean).join('\n'))
      if(m){
        if(m.file.lastModified>0)body.set('file_day',localDay(m.file.lastModified))
        body.set(m.video?'video':'photo',m.file,'media')
      }
      try{
        const result=await api('memories',body)
        if(!result)return
        if(result.duplicate)duplicates++;else saved++
        if(m){selected=selected.filter(s=>s!==m);URL.revokeObjectURL(m.url)}
      }catch(error){
        if(!m)throw error
        m.error=error.message
      }
      meter.value=i+1
    }
    $('#search').value=$('#kind').value=$('#month').value=''
    if(selected.length){
      if(annual&&saved){form.elements.anniversary.checked=false;updateUpload()}
      paintFiles()
    }else modal.close()
    if(saved&&!$('#memories').hidden)location.hash=annual?'anniversaries':favorite?'favorites':'memories'
    await refresh()
    if(data&&!$('#memories').hidden)search()
    if(!data)return
    toast([saved+'개 저장',duplicates&&duplicates+'개 중복 제외',selected.length&&selected.length+'개 확인 필요'].filter(Boolean).join(' · '))
  }finally{
    uploading=false;modal.oncancel=null;meter.hidden=true
    inputs.forEach(b=>b.disabled=false)
  }
})
let album=[],index=0,auto=false,slideTimer
function endAlbum(){
  auto=false;clearTimeout(slideTimer);album=[]
  $('#sequence').hidden=true;film.pause();film.removeAttribute('src');film.load()
}
function advance(n){
  clearTimeout(slideTimer)
  if(!album.length)return
  index=(n+album.length)%album.length
  if(!data.memories.some(m=>m.id===album[index].id)){modal.close();return}
  detail(album[index].id)
  $('#sequence').hidden=false
  text('#pause-album',auto?'일시정지':'이어보기')
  if(!auto)return
  if(shown.duration)film.play().catch(()=>toast('재생 버튼을 눌러 주세요.'))
  else slideTimer=setTimeout(()=>advance(index+1),5000)
}
on('#watch-all','click',()=>{album=matches();auto=true;advance(0)})
on('#prior','click',()=>advance(index-1))
on('#after','click',()=>advance(index+1))
on('#pause-album','click',()=>{auto=!auto;if(!auto)film.pause();advance(index)})
on('#memory-film','ended',()=>{if(auto)advance(index+1)})
on('#modal','close',()=>{if(!modal.open){endAlbum();releasePhotos()}})

// Device data are only a center point and state, never a camera stream.
let liveSense=null, senseVersion=0
function showSenses(s){
  liveSense=s
  const c=$('#gaze'),g=c.getContext('2d'),f=s.face||{x:.5,y:.5}
  g.clearRect(0,0,c.width,c.height)
  for(let k=0;k<=9;k++)for(let j=0;j<=4;j++){
    g.fillStyle='#b8d2c8';g.beginPath();g.arc(17+34*k,12+30*j,1.6,0,Math.PI*2);g.fill()
  }
  for(const x of [117,223]){
    g.fillStyle='#fff';g.beginPath();g.ellipse(x,72,43,50,0,0,Math.PI*2);g.fill()
    const dx=x+34*(f.x-.5),dy=72+42*(f.y-.5)
    g.fillStyle='#223f37';g.beginPath()
    if(s.touch){g.lineWidth=10;g.strokeStyle='#223f37';g.arc(x,81,21,Math.PI*1.1,Math.PI*1.9);g.stroke()}
    else{g.arc(dx,dy,24,0,Math.PI*2);g.fill();g.fillStyle='white';g.beginPath();g.arc(dx+7,dy-9,7,0,7);g.fill()}
  }
  const msg={demo:'모의 시선 · 눈 그림에서 얼굴 위치를 찍어 보세요.',live:s.face?'얼굴 중심을 따라 보고 있어요.':'얼굴을 기다리고 있어요.',error:'카메라 연결을 확인하세요.',off:'카메라 꺼짐'}
  const quiet=data.routines.quiet||s.quiet
  text('#eye-state',quiet?'조용한 시간 · 자동 반응을 쉬고 있어요.':s.mode==='offline'?'모터 서비스 연결 대기':msg[s.camera])
  text('#pet-state',(s.touch==='gpio'?'센서 터치 · ':s.touch==='web'?'화면 터치 · ':'')+
    ({started:s.reaction==='look'?'고개 돌리기':'쓰다듬기 반응',blocked:'동작 대기 중 · 예약하지 않아요',preview:'화면에서만 반응해요'}[s.outcome]||
    (s.gpio==='live'?'터치 센서 연결됨':s.gpio==='error'?'터치 센서 확인 필요':'영상은 저장하지 않아요.')))
  $('#pet').disabled=$('#test-touch').disabled=quiet||s.mode==='offline'
  $('#pet').hidden=!!quiet||s.mode==='offline'
  c.setAttribute('aria-disabled',quiet||s.camera!=='demo')
  c.tabIndex=c.getAttribute('aria-disabled')==='true'?-1:0
}
async function senses(action='senses',params){
  clearTimeout(sensorTimer)
  if(!data||($('#today').hidden&&$('#devices').hidden)||document.hidden||modal.open)return
  const version=++senseVersion
  try{
    const r=await api(action,params)
    if(r&&version===senseVersion&&data){
      showSenses(r)
      if(params){
        if(r.outcome!=='blocked')MomoLife.activity(action)
        MomoMirror.poll()
      }
      if(action==='touch'&&!$('#today').hidden)touchResponse(r)
    }
  }catch(err){if(params)toast(err.message)}
  finally{
    if(data&&version===senseVersion)sensorTimer=setTimeout(()=>senses(),liveSense?.camera==='live'?260:850)
  }
}
for(const id of ['#pet','#test-touch'])on(id,'click',()=>senses('touch',{}))
on('#gaze','click',e=>{
  if(liveSense?.camera!=='demo'||!data||data.routines.quiet||liveSense.quiet)return
  const r=e.currentTarget.getBoundingClientRect()
  return senses('face',{x:(e.clientX-r.x)/r.width,y:(e.clientY-r.y)/r.height})
})
on('#gaze','keydown',e=>{
  if(liveSense?.camera!=='demo'||!data||data.routines.quiet||liveSense.quiet)return
  const pos={ArrowUp:[.5,.1],ArrowDown:[.5,.9],ArrowLeft:[.1,.5],ArrowRight:[.9,.5]}[e.key]
  if(pos){e.preventDefault();return senses('face',{x:pos[0],y:pos[1]})}
})
async function talkStatus(){
  if(!data||($('#today').hidden&&$('#devices').hidden)||document.hidden)return
  const state=await api('companion')
  if(!state)return
  if(!thread.length&&!recent)text('#model-state',state.llm?'Qwen3 · 로컬 연결':'기본 응답 · 모델 대기')
  speechReady=state.transcribe
  if(!mic)$('#mic').disabled=!speechReady
  $('#mic').title=speechReady?'최대 15초, 로컬 음성 인식':'Jetson에 Whisper를 설치하세요.'
}

let photos=[],job,jobTimer,loading=false,viewer=null,jobVersion=0
const pending=()=>['sending','running'].includes(job?.state)
function views(){
  const list=$('#angle-list');list.replaceChildren()
  text('#generate',photos.length?photos.length+'장으로 모델 만들기':'모델 만들기')
  photos.forEach(({url,file},i)=>{
    const row=node('div','','attachment'),image=node('img','')
    image.src=url;image.alt='선택한 사진 '+(i+1)
    const info=node('div','')
    info.append(node('strong',i===0?'정면':'다른 각도 '+i),node('small',file.name))
    const group=node('div','','order')
    if(i>0){
      const up=node('button','↑','plain')
      up.setAttribute('aria-label','사진 '+(i+1)+' 앞으로')
      up.onclick=()=>{[photos[i-1],photos[i]]=[photos[i],photos[i-1]];views()}
      group.append(up)
    }
    const remove=node('button','×','plain')
    remove.setAttribute('aria-label','사진 '+(i+1)+' 빼기')
    remove.onclick=()=>{URL.revokeObjectURL(url);photos.splice(i,1);views()}
    group.append(remove);row.append(image,info,group);list.append(row)
  })
  $('#consent').checked=false
  toggleJob()
}
function clearViews(){for(const m of photos)URL.revokeObjectURL(m.url);photos=[];views()}
function toggleJob(){
  $('#generate').disabled=loading||pending()||!photos.length||!job?.permitted||!job.key||!$('#consent').checked
  $('#import-glb').disabled=loading||pending()
  $('#remove-glb').disabled=loading||pending()
  $('#views').disabled=$('#consent').disabled=loading||pending()
  $$('#angle-list button').forEach(b=>b.disabled=loading||pending())
}
on('#views','change',e=>{
  const files=Array.from(e.target.files);e.target.value=''
  if(photos.length+files.length>4)return toast('사진은 합해서 4장까지 선택해 주세요.')
  if(files.some(f=>f.size>8*1048576))return toast('한 장당 8 MiB 이하로 골라주세요.')
  for(const file of files)photos.push({file,url:URL.createObjectURL(file)})
  views()
})
on('#consent','change',toggleJob)
function closeViewer(){
  viewer?.dispose()
  viewer=null
  $('#avatar-canvas').hidden=true;$('#model-stage img').hidden=false
  text('#avatar-mode','기본 말티즈 예시')
  $('#reset-view').hidden=true
  text('#orbit-label','GLB를 불러와 회전할 수 있어요')
}
async function loadViewer(n){
  closeViewer()
  const [module,res]=await Promise.all([import('/static/orbit.js'),fetch('/api/avatar/model',{cache:'no-store'})])
  if(!res.ok)throw Error('모델을 열지 못했어요.')
  const bytes=await res.arrayBuffer()
  if(!data||n!==jobVersion)return
  $('#avatar-canvas').hidden=false
  const handle=await module.create($('#avatar-canvas'),bytes)
  if(!data||n!==jobVersion){handle.dispose();return}
  viewer=handle;$('#model-stage img').hidden=true
  text('#avatar-mode','내 강아지 · 3D')
  text('#orbit-label','드래그로 회전 · 두 손가락으로 확대')
  $('#reset-view').hidden=false
}
on('#reset-view','click',()=>viewer?.reset())
// A native file picker can stay open while a background status check starts.
let statusRead
function readModelStatus(){
  if(statusRead)return statusRead
  const reading=updateJob().finally(()=>{if(statusRead===reading)statusRead=null})
  statusRead=reading
  return reading
}
async function updateJob(action='',body){
  if(!data||loading)return
  const n=++jobVersion
  clearTimeout(jobTimer)
  loading=true;toggleJob()
  const label=value=>text('#model-status',value)
  if(action==='create')label('선택한 사진을 전송하고 있어요…')
  if(action==='import')label('GLB 파일 확인 중…')
  try{
    const previous=job
    const result=await api('avatar'+(action?'/'+action:''),body)
    if(!data||n!==jobVersion||!result)return
    job=result
    if(action==='create')clearViews()
    $('#model-progress').hidden=!pending()
    $('#model-progress').value=job.progress
    $('#poll-avatar').hidden=!pending()
    $('#download-glb').hidden=$('#remove-glb').hidden=!job.ready
    if(job.state==='running')label('모델 생성 중 · '+job.progress+'%')
    else if(job.state==='sending')label('Meshy 접수 확인 중…')
    else if(job.state==='uncertain')label('접수 여부를 Meshy에서 먼저 확인하세요. 자동으로 다시 결제하지 않아요.')
    else if(job.state==='failed')label('생성 실패 · Meshy에서 작업 상태를 확인하세요.')
    else if(!job.key)label('외부 생성 꺼짐 · Jetson에서 avatar.py key로 키를 저장하세요. GLB는 키 없이 열 수 있어요.')
    else label(job.permitted?'유료 생성 1회 허용됨':'유료 생성 잠김 · Jetson에서 avatar.py allow를 실행하세요.')
    if(!job.ready)closeViewer()
    else if(!viewer||action==='import'||previous?.state==='running'&&!pending()){
      try{await loadViewer(n)}catch{closeViewer();toast('WebGL 2와 모델 형식을 확인하세요. 저장 버튼으로 GLB를 받을 수 있어요.')}
    }
    if(pending()&&!$('#studio').hidden&&!document.hidden)jobTimer=setTimeout(()=>updateJob('refresh',{}),7000)
  }catch(err){
    if(n===jobVersion){
      if(action==='create')job=null
      label(err.message)
      $('#poll-avatar').hidden=false
    }
  }finally{if(n===jobVersion){loading=false;toggleJob()}}
}
on('#generate','click',async()=>{
  if($('#generate').disabled||!confirm('사진 '+photos.length+'장을 Meshy로 보내 유료 작업 한 건을 요청할까요? 완료되면 기존 로컬 모델이 교체됩니다.'))return
  const form=new FormData()
  for(const m of photos)form.append('views',m.file,'photo')
  form.set('consent','meshy-paid')
  await updateJob('create',form)
})
on('#import-glb','change',async e=>{
  const file=e.target.files[0];e.target.value=''
  if(!file)return
  if(file.size>32*1048576)return toast('GLB는 32 MiB 이하여야 해요.')
  if(statusRead)await statusRead
  if(!data)return
  if(!job||loading||pending())return toast('모델 상태를 확인한 뒤 파일을 다시 골라 주세요.')
  if(job?.ready&&!confirm('기존 로컬 3D 모델을 교체할까요?'))return
  const body=new FormData();body.set('model',file,'model.glb')
  return updateJob('import',body)
})
on('#remove-glb','click',()=>{if(confirm('이 서버의 모델만 삭제합니다. Meshy에 저장된 파일은 별도로 관리해야 해요. 삭제할까요?'))return updateJob('delete',{})})
on('#poll-avatar','click',()=>pending()?updateJob('refresh',{}):readModelStatus())
function pageChange(){
  clearTimeout(jobTimer)
  if(!data||document.hidden||$('#today').hidden)stopMic(false)
  if(!data||document.hidden||($('#today').hidden&&$('#devices').hidden))clearTimeout(sensorTimer)
  else {talkStatus().catch(()=>{});senses()}
  if(data&&!document.hidden&&!$('#studio').hidden)readModelStatus()
}
window.addEventListener('momo-page',pageChange)
document.addEventListener('visibilitychange',pageChange)
window.addEventListener('pagehide',()=>stopMic(false))
on('#modal','close',()=>{if(!modal.open)senses()})
window.addEventListener('momo-logout',()=>{
  senseVersion++;jobVersion++;loading=false;job=null;statusRead=null
  clearTimeout(jobTimer);clearTimeout(sensorTimer)
  resetChat(false);stopMic(false);closeViewer();clearViews();releasePhotos();endAlbum()
  $('#change').reset();text('#reply-text','')
})
setInterval(()=>{
  if(!data||document.hidden)return
  if(!$('#studio').hidden&&(!job||!pending())&&(!job?.permitted||!job?.key))readModelStatus()
  if(!$('#today').hidden&&!thread.length&&!recent)talkStatus().catch(()=>{})
},15000)
pageChange()
