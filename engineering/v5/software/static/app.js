'use strict'
const $ = s => document.querySelector(s)
const $$ = s => document.querySelectorAll(s)
const modal = $('#modal'), video = $('#movie')
const sign = $('#sign'), app = $('#app')
let data, shown, toastTimer, revision = 0, activeVideo = false
const text = (selector, value) => { $(selector).textContent = value }
const readableDate = day => day.replaceAll('-', '. ')
const dateLabel = now => now.toLocaleDateString('ko-KR', {month:'long',day:'numeric',weekday:'long'})
function toast(value) {
  if(modal.open) {
    text('#form-error', value)
    $('#form-error').scrollIntoView({block:'nearest'})
    return
  }
  text('#toast', value)
  $('#toast').hidden = false
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => $('#toast').hidden=true, 3700)
}
function connected(ok) {
  $('.online').classList.toggle('offline', !ok)
  text('#connected', ok ? '연결됨' : '연결 끊김')
}
function clearSession() {
  window.dispatchEvent(new Event('momo-logout'))
  data = undefined
  revision++
  driveVersion++
  clearTimeout(driveTimer)
  showDrive({mode:'offline',phase:'offline'})
  modal.close()
  video.pause()
  video.removeAttribute('src')
  activeVideo = false
  video.load()
  window.speechSynthesis?.cancel()
  $('#recent').replaceChildren()
  $('#shelf').replaceChildren()
  $('#pair-form').reset()
  $('#ask').reset()
  $('#search').value = ''
  text('#pair-error','')
  sign.hidden = false
  app.hidden = true
}
async function api(url, body, method = body===undefined ? 'GET':'POST') {
  const options = {method,headers:{'X-Maltese-UI':'1'},cache:'no-store'}
  if(body instanceof Blob || body instanceof FormData) options.body = body
  else if(body !== undefined) {
    options.headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(body)
  }
  let response
  try {
    response = await fetch('/api/'+url, options)
  } catch {
    connected(false)
    if (!data) {clearSession();text('#pair-error','서버 연결을 확인하고 다시 시도해 주세요.')}
    throw Error('서버에 연결할 수 없어요.')
  }
  connected(true)
  if(response.status===401 && url !== 'login') {clearSession();return null}
  if(response.ok&&(url==='cover/render'||url==='place/render'))return response
  const json = await response.json()
  if(!response.ok) throw Error(json.error || '요청을 처리할 수 없어요.')
  return json
}
function on(selector,event,fn) {
  $(selector).addEventListener(event, async e => {
    if(event==='submit') e.preventDefault()
    try {await fn(e)}
    catch(error) {toast(error.message)}
  })
}
function navigate() {
  const dest=location.hash.slice(1)
  const page = ['memories','favorites','anniversaries'].includes(dest)?'memories':
    ['devices','studio'].includes(dest)?dest:'today'
  $$('main>section').forEach(s => s.hidden=s.id!==page)
  $$('nav a').forEach(a => {
    if(a.hash==='#'+page) a.setAttribute('aria-current','page')
    else a.removeAttribute('aria-current')
  })
  if(page!=='today')closePreview()
  if(page!=='memories')$('#shelf').replaceChildren()
  if(page==='memories' && data){
    $$('.album-nav a').forEach(a=>{
      if(a.hash===location.hash)a.setAttribute('aria-current','page')
      else a.removeAttribute('aria-current')
    })
    search()
  }
  window.scrollTo(0,0)
  window.dispatchEvent(new Event('momo-page'))
}
window.addEventListener('hashchange', navigate)
function dialog(page,title) {
  for(const id of ['detail','upload','secret','change','routines','painting']) $('#'+id).hidden = page!==id
  text('#modal-title',title)
  text('#form-error','')
  if(!modal.open)modal.showModal()
}
on('#close-dialog','click',()=>modal.close())
on('#modal','close',()=>{
  if(modal.open)return
  text('#secret-data','')
  text('#photo-note','')
  text('#modal-title','')
  $('#photo').removeAttribute('src')
  $('#upload').reset()
  shown=undefined
})
function detail(id) {
  shown=data.memories.find(m=>m.id===Number(id))
  if(!shown) return
  $('#photo').hidden = !shown.photo
  if(shown.photo) $('#photo').src = '/api/memories/'+shown.id+'/photo'
  const film=$('#memory-film')
  film.pause()
  film.hidden=!shown.duration
  film.muted=data.routines.quiet
  if(shown.duration)film.src='/api/memories/'+shown.id+'/video'
  else film.removeAttribute('src')
  showCaption()
  paintMarks()
  dialog('detail',shown.title)
}
function showCaption(){
  text('#photo-day',readableDate(shown.day)+(shown.duration?' · 영상 '+shown.duration+'초':''))
  text('#photo-note',shown.note)
  $('#photo-note').hidden=!shown.note
}
function node(tag,value,className) {
  const el=document.createElement(tag)
  el.textContent=value
  if(className)el.className=className
  return el
}
function matches(){
  const q=$('#search').value.trim().toLowerCase(),filter=$('#kind').value,month=$('#month').value
  const items=location.hash==='#anniversaries'?events().map(e=>e.memory):
    location.hash==='#favorites'?data.memories.filter(m=>m.favorite):data.memories
  return items.filter(m=>(!filter || filter===(m.duration?'video':m.photo?'photo':'note'))
    && m.day.startsWith(month) && (m.title+' '+m.note+' '+m.day).toLowerCase().includes(q))
}
function search(){
  const month=$('#month'),prior=month.value
  month.replaceChildren(new Option('전체 기간',''))
  for(const ym of new Set(data.memories.map(m=>m.day.slice(0,7))))month.add(new Option(ym,ym))
  month.value=Array.from(month.options).some(o=>o.value===prior)?prior:''
  const items=matches()
  $('#watch-all').disabled=!items.length
  $('#clear-filters').hidden=!($('#search').value||$('#kind').value||month.value)
  text('#result-count',items.length+'개'+(location.hash==='#anniversaries'?' · 다가오는 순서':' · 최신순'))
  list('#shelf',items)
}
on('#kind','change',search)
on('#month','change',search)
on('#search','input',search)
function reply(message,id){
  text('#reply-text',message)
  const m=data.memories.find(m=>m.id===Number(id))
  $('#open-recall').hidden=!m
  if(!m){
    text('#open-recall','')
    $('#open-recall').onclick=null
  }else{
    text('#open-recall',m.title+' 보기')
    $('#open-recall').onclick=()=>detail(m.id)
  }
}
function draw(prev){
  const first=!prev
  if(first){
    sign.hidden=true
    app.hidden=false
    navigate()
    readDrive()
  }
  text('#date',dateLabel(new Date(data.routines.today+'T12:00:00')))
  $$('.pet').forEach(el=>el.textContent=data.name)
  $('.hello').classList.toggle('long-name',Array.from(data.name).length>4)
  if(first||data.name!==prev.name) $('#rename input').value=data.name
  const isHome=data.presence==='home'
  text('#at-home',isHome?'함께 있는 중':data.presence==='away'?'외출 중':'귀가 알림')
  text('#arrive',isHome?'외출할게':'다녀왔어')
  const who={dashboard:'직접 알림',ble:'BLE 태그',phone:'휴대폰 자동화'}
  const when=new Date(Number(data.changed)*1000)
  text('#last-seen',data.source?who[data.source]+' · '+when.toLocaleString('ko-KR',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'}):'첫 인사를 건네 보세요.')
  if(first||prev.routines.manual_only!==data.routines.manual_only||prev.message!==data.message||prev.name!==data.name||prev.highlight!==data.highlight){
    if(!first)window.dispatchEvent(new Event('momo-clear-talk'))
    reply(data.message||welcome(),data.highlight)
  }
  const changed=first||JSON.stringify(prev.memories)!==JSON.stringify(data.memories)
  updateDiary(prev,changed)
  updateCover(prev)
  MomoPersonal.sync(data.avatar)
  MomoLife.update(data,prev)
  if(prev&&isHome&&prev.presence!=='home'&&data.greeting_motion)MomoLife.activity('greet')
  if(changed||prev.routines.today!==data.routines.today){
    if(!first)window.dispatchEvent(new CustomEvent('momo-archive',{detail:prev.memories}))
    text('#count','함께한 순간 '+data.memories.length+'개')
    if(!first&&!$('#memories').hidden)search()
    if(shown){
      const next=data.memories.find(m=>m.id===shown.id)
      if(!next) modal.close()
      else if(!$('#detail').hidden){
        shown=next
        text('#modal-title',shown.title)
        showCaption()
        paintMarks()
      }
    }
  }
  $('#film-link').hidden=!data.video
  if(!data.video){
    $('#play-btn').disabled=true
    text('#play-btn span','렌더링 준비 중')
    text('#motion-kind','정적 미리보기')
  }else if(!activeVideo){
    activeVideo=true
    video.src='/api/video'
    $('#play-btn').disabled=false
    text('#play-btn span','인사 동작 보기')
    text('#motion-kind','머리 · 꼬리')
  }
  const server=data.server
  text('#metrics',server.model+' · 저장 여유 '+server.free_gb+' GB · CPU 온도 '+(server.temperature===null?'미수신':server.temperature+' °C'))
  text('#devices-count',data.devices+'대')
  text('#session-status',data.tls?'같은 네트워크에 있는 기기의 브라우저에서 이 주소를 열고 연결 번호를 입력하세요.':'이 컴퓨터에서만 접속할 수 있어요. 휴대폰으로 연결하려면 서버에서 가정망 HTTPS를 설정하세요.')
  text('#ble-line',data.ble?'BLE 태그 수신기가 켜져 있어요.':'BLE 수신기 꺼짐 · 서버에서 태그를 등록해 주세요.')
  text('#phone-line',data.phone?'휴대폰 자동화 키가 발급되어 있어요.':'휴대폰의 집 도착·출발 자동화에 연결할 수 있어요.')
  $('#revoke').hidden=!data.phone
  text('#new-token',data.phone?'새 키 발급':'휴대폰 자동화 연결')
}
async function refresh(){
  const seq=++revision
  const next=await api('state')
  if(!next||seq!==revision)return
  const prev=data
  data=next
  draw(prev)
}
async function play(restart=false){
  if(!data?.video)return
  if(restart)video.currentTime=0
  try {await video.play(); $('.preview').hidden=false}
  catch{toast('아래 재생 버튼으로 인사 동작을 확인해 주세요.')}
}
function closePreview(){
  $('.preview').hidden=true
  video.pause()
  if(activeVideo)video.currentTime=0
}
on('#end-preview','click',closePreview)
on('#movie','ended',closePreview)
on('#play-btn','click',()=>video.paused?play():video.pause())
for(const type of ['play','pause','ended'])on('#movie',type,()=>{
  if(!data?.video)return
  const idle=video.paused||video.ended
  $('#play-btn use').setAttribute('href',idle?'#play':'#pause')
  text('#play-btn span',!idle?'잠시 멈춤':video.ended?'다시 보기':video.currentTime?'이어서 보기':'인사 동작 보기')
})
on('#movie','error',()=>{if(activeVideo)toast('영상을 열 수 없어요. 서버의 MP4 파일을 확인해 주세요.')})
on('#pair-form','submit',async()=>{
  try{
    await api('login',{code:$('#pin').value.trim()})
    $('#pin').value=''
    await refresh()
  }catch(error){text('#pair-error',error.message)}
})
on('#logout','click',async()=>{
  await api('logout',{})
  clearSession()
})
on('#arrive','click',async()=>{
  const state=data.presence==='home'?'away':'home'
  await api('presence',{state})
  await refresh()
})
on('#rename','submit',async()=>{
  await api('name',{name:$('#rename input').value.trim()})
  await refresh()
  toast('이름을 저장했어요.')
})
async function recall(params){
  const result=await api('recall',params)
  if(!result)return
  if(modal.open) modal.close()
  if(location.hash!=='#today' && $('#today').hidden)location.hash='today'
  await refresh()
  if(!data)return
  reply(result.reply,result.id)
  if(result.id)detail(result.id)
}
on('#remember','click',()=>recall({}))
on('#speak','click',async()=>{
  const current=await api('state')
  if(!current||!data)return
  if(current.routines.manual_only!==data.routines.manual_only)return refresh()
  if(current.routines.quiet)return toast('조용한 시간에는 읽어주기를 쉬어요.')
  const speaker=window.speechSynthesis
  const voice=speaker?.getVoices().find(v=>v.localService && v.lang.startsWith('ko'))
  if(!voice)return toast('이 기기에 한국어 오프라인 음성을 설치해 주세요.')
  speaker.cancel()
  const speech=new SpeechSynthesisUtterance($('#reply-text').textContent)
  speech.voice=voice
  speech.lang='ko-KR'
  speaker.speak(speech)
})
window.speechSynthesis?.getVoices()
on('#erase','click',async()=>{
  if(!confirm('이 추억과 첨부 파일을 보관함에서 삭제할까요?'))return
  await api('memories/'+shown.id,undefined,'DELETE')
  modal.close()
  await refresh()
  toast('추억을 삭제했어요.')
})
function secret(title,note,value,isCode=false) {
  text('#secret-note',note)
  text('#secret-data',value)
  text('#copy','복사하기')
  $('#secret-data').classList.toggle('code',isCode)
  dialog('secret',title)
}
on('#new-code','click',async()=>{
  const result=await api('pair',{})
  if(result)secret('일회용 연결 번호','이 주소를 연 다른 기기에 10분 안에 입력해 주세요. 추억과 설정을 함께 관리하게 돼요.',result.code,true)
})
on('#new-token','click',async()=>{
  if(data.phone&&!confirm('현재 자동화 키를 끊고 새 키를 만들까요?'))return
  const result=await api('phone-token',{})
  if(!result)return
  secret('휴대폰 자동화 키','한 번만 보여 드려요. “집에 도착”과 “집에서 출발” 동작에 각각 다음 POST 주소와 Authorization 헤더를 등록하세요. 연결에는 가정망 HTTPS 주소가 필요해요.',
    'POST '+location.origin+'/api/phone/home\nPOST '+location.origin+'/api/phone/away\n\nAuthorization: Bearer '+result.token)
  await refresh()
})
on('#copy','click',async()=>{
  try{await navigator.clipboard.writeText($('#secret-data').textContent);text('#copy','복사 완료')}
  catch{toast('위 내용을 길게 눌러 복사해 주세요.')}
})
on('#revoke','click',async()=>{
  if(!confirm('휴대폰 자동화 키를 폐기할까요?'))return
  await api('phone-token',undefined,'DELETE')
  await refresh()
})
window.addEventListener('DOMContentLoaded',()=>refresh().catch(error=>toast(error.message)))
setInterval(()=>{if(data&&!document.hidden)refresh().catch(()=>{})},5000)
document.addEventListener('visibilitychange',()=>{if(data&&!document.hidden)refresh().catch(()=>{})})

// The ticket comes only from the current, permitted service state. Video playback never drives PWM.
const drives = $$('[data-motion]')
const driveName = Object.fromEntries(Array.from(drives,b=>[b.dataset.motion,b.textContent]))
Object.assign(driveName,{look:'눈 맞추기',pet:'쓰다듬기'})
let driveVersion=0, driveState=null, driveTimer
function showDrive(state){
  driveState=state
  window.MomoMirror?.status(state)
  const usb=state.mode==='usb', offline=state.mode==='offline'
  const moving=['starting','playing','stopping'].includes(state.phase)
  $('.drive').dataset.mode=state.mode
  $('.drive').dataset.phase=state.phase
  text('#drive-mode',offline?'연결 안 됨':usb?'실물 USB':'시뮬레이션')
  let msg
  if(offline) msg='모터 서비스에 연결되지 않았어요. Jetson에서 motor.py serve로 시뮬레이션을 시작할 수 있어요.'
  else if(state.phase==='fault') msg='구동 오류 · '+state.error+' · 물리 전원을 차단하고 연결과 제어기를 점검하세요.'
  else if(moving) msg=state.phase==='stopping'?'정지 응답을 기다리고 있어요.':usb?'실물 모터에 명령을 보내고 있어요.':'가상 제어기에서 동작을 시험하고 있어요.'
  else if(state.cooldown) msg='다음 동작까지 '+state.cooldown+'초 남았어요.'
  else if(data?.routines.quiet) msg='조용한 시간이에요. 자동 동작은 쉬고 직접 제어만 할 수 있어요.'
  else if(!usb) msg='실물 모터를 연결하지 않고 한 번씩 시험할 수 있어요. 새 귀가 신호에도 반응합니다.'
  else if(state.manual) msg='수동 동작 1회 허용 · 남은 시간 '+state.expires_in+'초'
  else if(state.arrival) msg='다음 귀가 인사 1회 허용 · 남은 시간 '+state.expires_in+'초'
  else msg='출력 차단 중 · 실물 동작은 Jetson에서 한 번씩 허용하세요.'
  text('#drive-state',msg)
  for(const b of drives){
    b.disabled=!state.manual || !state.ticket
    b.classList.toggle('running',moving && b.dataset.motion===state.action)
  }
  $('#drive-stop').disabled=offline || state.phase==='fault' || (!moving && !(usb && (state.manual||state.arrival)))
  $('#quick-stop').hidden=!(usb && (moving||state.manual||state.arrival))
  const detail=state.result==='stopped'?'정지됨':state.result==='done'?'전송 완료':state.phase==='fault'?'오류':moving?'전송 중':''
  text('#drive-name',state.action?(driveName[state.action]+' · '+detail):'명령 대기')
  text('#drive-count',state.frames?state.done+' / '+state.frames+' 프레임':'')
  $('#drive-progress').max=state.frames||1
  $('#drive-progress').value=state.done||0
  $$('.drive-readings>div').forEach((el,i)=>{
    const deg=state.joint_deg?.[i], pwm=state.pwm_us?.[i]
    el.querySelector('strong').textContent=Number.isFinite(deg)?deg.toFixed(1)+'°':'—'
    el.querySelector('small').textContent='PWM '+i+(pwm?' · '+pwm+' μs':'')
  })
  return moving
}
async function readDrive(command){
  clearTimeout(driveTimer)
  if(!data || (document.hidden && !command))return
  const v=++driveVersion
  let fast=false
  try{
    const status=command?.simulate ? await api('simulate',{ticket:command.ticket}) : await api('drive',command)
    if(status && data && v===driveVersion) fast=showDrive(status)
  }catch(err){
    if(v===driveVersion && data){
      showDrive({mode:'offline',phase:'offline'})
      if(command)toast(command.action==='stop'?'정지 응답이 없어요. 물리 차단기를 사용하세요.':err.message)
    }
  }finally{
    if(data && v===driveVersion)driveTimer=setTimeout(()=>readDrive(),fast?180:1200)
  }
}
for(const button of drives)button.addEventListener('click',async()=>{
  if(!driveState?.manual||button.disabled)return
  const action=button.dataset.motion, ticket=driveState.ticket
  if(driveState.mode==='usb'&&!confirm('실물에서 '+driveName[action]+' 동작을 한 번 실행할까요? 가동 범위와 물리 차단기를 확인하세요.'))return
  drives.forEach(b=>b.disabled=true)
  await readDrive({action,ticket})
  MomoMirror.poll()
})
for(const id of ['#drive-stop','#quick-stop'])on(id,'click',()=>readDrive({action:'stop'}))
document.addEventListener('visibilitychange',()=>{if(!document.hidden)readDrive()})
