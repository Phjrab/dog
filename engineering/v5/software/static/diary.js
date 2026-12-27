'use strict'
// Annual dates and quiet hours follow the home server, even when a phone is travelling.
const formPrefs=$('#routines')
const controls=['manual_only','quiet_now','quiet_enabled','quiet_start','quiet_end']
let baseline={},feedbackTimer

function events(){
  const memories=new Map(data.memories.map(m=>[m.id,m]))
  return data.occasions.map(e=>({...e,memory:memories.get(e.id)}))
}
function when(e){
  return e.days===0?'오늘':e.days===1?'내일':e.days+'일 후'
}
function annualLabel(e){
  const [,month,day]=e.date.split('-')
  return +month+'월 '+Number(day)+'일'+(e.years?' · '+e.years+'주년':'')
}
function chatControls(){
  const manual=data.routines.manual_only
  const box=$('#use-memory')
  box.parentElement.hidden=manual&&!pinned
  box.parentElement.lastChild.textContent=pinned?'이 추억 참고':'내 추억 참고'
  $('#pick-one').hidden=!manual||!!pinned
  $('#memory-tab').hidden=manual
  text('#recall-policy',manual?'직접 선택 중':'추억 설정')
}
function welcome(){
  return data.routines.manual_only?'오늘은 무슨 얘기부터 할까?':'오늘 하루는 어땠어? 같이 얘기하자.'
}
function previewSchedule(){
  const f=formPrefs.elements
  const start=f.quiet_start.value,end=f.quiet_end.value
  const now=data.routines
  const timed=f.quiet_enabled.checked
  $('#schedule').hidden=!timed
  f.quiet_start.disabled=f.quiet_end.disabled=!timed
  let msg='기기 시각 '+now.clock+' ('+now.zone+')'
  if(timed&&start&&end){
    msg+=' · '+(start===end?'시작과 끝을 다르게 설정해 주세요.':
      start+'부터 '+(end<start?'다음 날 ':'')+end+'까지')
  }
  if(timed&&f.quiet_now.checked)msg+=' · 직접 끈 뒤에도 예약 시간에는 조용히 지내요.'
  text('#schedule-status',msg)
}
function openRoutines(){
  baseline={...data.routines}
  for(const key of controls){
    const field=formPrefs.elements[key]
    if(field.type==='checkbox')field.checked=baseline[key]
    else field.value=baseline[key]
  }
  previewSchedule()
  dialog('routines','추억과 조용한 시간')
}
on('#pick-one','click',()=>{location.hash='memories'})
$$('[data-routines]').forEach(b=>b.onclick=openRoutines)
on('#routines','input',previewSchedule)
on('#routines','submit',async()=>{
  const changes={}
  for(const key of controls){
    const field=formPrefs.elements[key]
    const value=field.type==='checkbox'?field.checked:field.value
    if(value!==baseline[key]&&!field.disabled)changes[key]=value
  }
  if(!Object.keys(changes).length){modal.close();return}
  const submit=$('#routines button')
  submit.disabled=true
  try{
    const result=await api('routines',changes)
    if(!result)return
    if(!formPrefs.hidden)modal.close()
    await refresh()
    if(data)toast(result.quiet?'설정을 저장했어요. 지금은 조용한 시간이에요.':'설정을 저장했어요.')
  }finally{submit.disabled=false}
})
function countdown(){
  const container=$('#upcoming')
  container.replaceChildren()
  const manual=data.routines.manual_only
  const dates=manual?[]:events()
  $('#dates .more').hidden=dates.length<=3
  if(!dates.length){
    const line=node('div','','blank-date')
    const message=node('div','')
    message.append(node('b',manual?'직접 고른 추억만 이야기해요.':'함께한 첫날이 언제였나요?'),
      node('p',manual?'기념일과 사진은 앨범에서 볼 수 있어요.':'기억하고 싶은 날을 적어 두면 매년 이곳에서 알려 드려요.'))
    const art=node('img','')
    art.alt='';art.src='/static/cake.svg'
    line.append(art,message)
    container.append(line)
    if(manual)$('#dates .more').hidden=false
    return
  }
  for(const date of dates.slice(0,3)){
    const btn=node('button','','occasion')
    const label=node('div','')
    label.append(node('strong',date.memory.title),node('small',annualLabel(date)))
    const days=node('span',when(date))
    if(!date.days)days.className='is-today'
    btn.append(label,days,icon('next'))
    btn.onclick=()=>detail(date.id)
    container.append(btn)
  }
}
function updateDiary(prev,changed){
  const r=data.routines
  const manualChanged=!prev||prev.routines.manual_only!==r.manual_only
  if(manualChanged){
    if(!chat)mode(true)
    chatControls()
  }
  if(changed||manualChanged||prev.routines.today!==r.today){
    countdown()
    const favorites=data.memories.filter(m=>m.favorite)
    const picks=favorites.length?favorites:data.memories
    $('#picks').hidden=r.manual_only
    text('#recent-title',favorites.length?'좋아하는 추억':'최근 추억')
    const link=$('#picks a')
    link.href=favorites.length?'#favorites':'#memories'
    link.firstChild.textContent=favorites.length?'좋아하는 추억 모두 보기 ':'앨범 열기 '
    list('#recent',r.manual_only?[]:picks.slice(0,3))
  }
  if(r.quiet&&(!prev||!prev.routines.quiet)){
    window.speechSynthesis?.cancel()
    closePreview()
    $('#pet').hidden=true
    if(!film.paused)film.muted=true
  }
  $('#speak').disabled=r.quiet
  $('#speak').title=r.quiet?'조용한 시간에는 읽어주기를 쉬어요.':'내 기기에서 읽기'
  $('.quiet-link').setAttribute('aria-label',r.quiet?'조용한 시간 중 · 추억과 시간 설정':'조용한 시간과 추억 설정')
  $('.quiet-link').classList.toggle('active',r.quiet)
  text('#quiet-label',r.quiet?'조용한 시간 중':'조용한 시간')
  text('#summary',(r.manual_only?'내가 고른 추억만':'관련 추억 자동 찾기')+
    ' · '+(r.quiet_now?'지금부터 조용히':r.quiet?'조용한 시간 중':'일반 모드')+
    (r.quiet_enabled?' · 매일 '+r.quiet_start+' ~ '+r.quiet_end:''))
  if(!formPrefs.hidden)previewSchedule()
}
function touchResponse(s){
  const el=$('#feedback')
  text('#feedback',s.outcome==='blocked'?'잠시 쉬고 있어요':s.outcome==='preview'?'쓰다듬었어요 · 화면 반응':'쓰다듬었어요')
  el.hidden=false
  clearTimeout(feedbackTimer)
  feedbackTimer=setTimeout(()=>el.hidden=true,2100)
}
function icon(id){
  const ns='http://www.w3.org/2000/svg'
  const svg=document.createElementNS(ns,'svg'),use=document.createElementNS(ns,'use')
  use.setAttribute('href','#'+id)
  svg.setAttribute('aria-hidden','true')
  svg.append(use)
  return svg
}
function paintMarks(){
  $('#like').setAttribute('aria-pressed',shown.favorite)
  $('#annual').setAttribute('aria-pressed',shown.anniversary)
  const e=data.occasions.find(v=>v.id===shown.id)
  $('#annual-note').hidden=!e
  if(e)text('#annual-note',when(e)+' · '+annualLabel(e)+(shown.day.endsWith('02-29')?' (평년에는 2월 28일)':''))
}
async function setMark(item,field,btn){
  const keyboard=btn.matches(':focus-visible')
  const newValue=!item[field]
  btn.disabled=true
  try{
    if(!await api('memories/'+item.id+'/marks',{[field]:newValue}))return
    await refresh()
    if(!data)return
    if(!modal.open){
      // After repaint keep keyboard navigation near the edited item.
      const wrap=$('#memories').hidden?'#recent':'#shelf'
      const focus=$(wrap+' [data-heart="'+item.id+'"]')||$(wrap+' .heart')||$('.album-nav [aria-current]')
      if(focus && keyboard)focus.focus({preventScroll:true})
      toast(newValue?'좋아하는 추억에 담았어요.':'좋아하는 추억에서 뺐어요.')
    }
  }finally{btn.disabled=false}
}
on('#like','click',e=>setMark(shown,'favorite',e.currentTarget))
on('#annual','click',e=>setMark(shown,'anniversary',e.currentTarget))
on('#clear-filters','click',()=>{
  $('#search').value=$('#kind').value=$('#month').value=''
  search()
})
function list(selector,items){
  const container=$(selector)
  container.replaceChildren()
  if(!items.length){
    if(selector==='#recent'&&data.routines.manual_only)return
    const filtered=selector==='#shelf'&&!$('#clear-filters').hidden
    const fav=selector==='#shelf'&&location.hash==='#favorites'
    const annual=selector==='#shelf'&&location.hash==='#anniversaries'
    const empty=node('div','','empty')
    const btn=node('button',filtered?'조건 지우기':fav?'전체 보기':annual?'기념일 추가':'추억 추가','tint')
    const message=filtered?'조건에 맞는 추억이 없어요.':fav?'다시 보고 싶은 추억에 하트를 눌러 주세요.':
      annual?'기념일로 표시한 추억을 여기에서 볼 수 있어요.':'첫 사진이나 짧은 글로 앨범을 시작해 보세요.'
    btn.onclick=()=>{if(filtered)$('#clear-filters').click();else if(fav)location.hash='memories';else openUpload(annual)}
    empty.append(node('p',message),btn)
    container.append(empty)
    return
  }
  for(const m of items){
    const tile=node('div','','keepsake')
    const b=node('button','','memory')
    const image=node('span','','print')
    if(m.photo||m.duration){
      const img=node('img','')
      img.src='/api/memories/'+m.id+'/photo?size=small'
      img.alt='';img.loading='lazy'
      image.append(img)
      if(m.duration){
        const play=node('span',m.duration+'초','duration')
        play.prepend(icon('play'))
        image.append(play)
      }
    }else{
      image.classList.add('paper')
      image.append(node('span',m.note||m.title))
    }
    const info=node('span','','info')
    const caption=node('strong',m.title)
    if(m.anniversary)caption.prepend(icon('calendar'))
    const anniversary=location.hash==='#anniversaries'&&selector==='#shelf'&&data.occasions.find(e=>e.id===m.id)
    info.append(caption,node('small',anniversary?annualLabel(anniversary)+' · '+when(anniversary):readableDate(m.day)))
    b.append(image,info)
    b.onclick=()=>detail(m.id)
    const like=node('button','','heart icon')
    like.dataset.heart=m.id
    like.setAttribute('aria-label',m.title+' 좋아하는 추억')
    like.setAttribute('aria-pressed',m.favorite)
    like.append(icon('heart'))
    like.onclick=()=>setMark(m,'favorite',like).catch(e=>toast(e.message))
    tile.append(b,like)
    container.append(tile)
  }
}
window.addEventListener('momo-logout',()=>{
  $('#upcoming').replaceChildren()
  formPrefs.reset()
  liveSense=null
  $('#pet').hidden=true
  baseline={}
  closePreview()
  $('#feedback').hidden=true
  $('#use-memory').checked=true
  $('#kind').value=$('#month').value=''
})
