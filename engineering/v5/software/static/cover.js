'use strict'
// Keep source photos and unsaved art in this tab only. Calendar changes replace just the landscape.
const painter = $('#painting'), references = [], season = $('#season'), light = $('#light')
let baseCover, chosen, draft, drawing=false, authorization=null, artGeneration=0
const stockDog='/static/scenes/maltese.webp'
function portraitURL(version){
  return version==='default'?stockDog:'/api/cover/image?v='+encodeURIComponent(version)
}
function paintScene(selector,month,period,dog){
  const layer=$(selector)
  layer.dataset.period=period
  const background=layer.querySelector('.panorama'), subject=layer.querySelector('.painted-dog')
  const custom=placeEditor.background(selector==='.proof')
  layer.classList.toggle('custom-place',!!custom)
  layer.dataset.season=month
  const view=custom||'/static/scenes/'+month+'-'+period+'.webp'
  if(background.getAttribute('src')!==view)background.src=view
  if(subject.getAttribute('src')!==dog)subject.src=dog
  layer.classList.toggle('stock',dog===stockDog)
}
function updateCover(prev){
  const c=data.cover
  if(!prev||data.place.revision!==prev.place.revision||c.revision!==prev.cover.revision||c.period!==prev.cover.period||c.season!==prev.cover.season){
    paintScene('.landscape',c.season,c.period,portraitURL(c.revision))
    if(!prev||c.revision!==prev.cover.revision){
      const avatar=$('.reply img')
      avatar.classList.toggle('custom-dog',c.revision!=='default')
      avatar.src=c.revision==='default'?'/static/icon.svg':portraitURL(c.revision)
    }
    if(!painter.hidden&&modal.open)previewCover()
  }
}
function previewCover(){
  const now=season.value===data.cover.season&&light.value===data.cover.period
  text('#scene-hint',now?'기기 시각에 맞춰 자동으로 바뀌어요.':'미리보기예요. 적용하면 기기 시각에 맞춰 보여요.')
  $('#back-now').disabled=now
  paintScene('.proof',season.value,light.value,draft?.url||portraitURL(data.cover.revision))
}
function currentView(){
  season.value=data.cover.season
  light.value=data.cover.period
  previewCover()
}
on('#season','change',previewCover)
on('#light','change',previewCover)
on('#back-now','click',currentView)
function clearDraft(){
  if(draft)URL.revokeObjectURL(draft.url)
  draft=null
  $('#save-png').removeAttribute('href')
  $('#art-result').textContent=''
  $('#form-error').textContent=''
}
function releaseArt(){
  artGeneration++
  drawing=false
  painter.hidden=true
  $('#close-dialog').disabled=false
  modal.oncancel=null
  clearDraft()
  for(const r of references)URL.revokeObjectURL(r.url)
  references.length=0
  chosen=null
  $('#references').replaceChildren()
  $('#cover-grid').replaceChildren()
  placeEditor.release()
  $('.proof .panorama').removeAttribute('src')
  $('.proof .painted-dog').removeAttribute('src')
  $('#cover-files').value=''
  $('#cover-library').hidden=true
  $('#art-extra').open=false
  $('#art-consent').checked=$('#use-painter').checked=false
  authorization=null
}
window.addEventListener('momo-logout',()=>{
  releaseArt()
  $('.landscape .panorama').removeAttribute('src')
  $('.landscape .painted-dog').removeAttribute('src')
  $('.reply img').src='/static/icon.svg'
})
on('#modal','close',()=>{if(!modal.open&&!painter.hidden)releaseArt()})

function syncActions(){
  const paid=$('#use-painter').checked
  const ready=authorization?.permitted
  $('#art-permission').hidden=!paid
  $('#local-description').hidden=paid||!!draft
  $('#use-painter').disabled=drawing||!ready
  $('#art-consent').disabled=drawing
  $('#default-art').hidden=baseCover==='default'||!!draft
  $('#save-png').hidden=!draft
  $('#apply-art').hidden=!draft
  $('#render-art').hidden=!!draft
  $('#render-art').disabled=drawing||!references.length||(paid&&(!ready||!$('#art-consent').checked))
  text('#render-art',drawing?'처리 중…':paid?'유료로 그리기':'그림 만들기')
  $('#close-dialog').disabled=drawing
  modal.oncancel=drawing?e=>e.preventDefault():null
  $('#cover-files').disabled=drawing||references.length>=6
  $('#from-album').disabled=drawing
  $('#apply-art').disabled=$('#default-art').disabled=drawing
  $$('#references button,#cover-grid button').forEach(b=>b.disabled=drawing)
  placeEditor.sync()
  $('#art-extra').hidden=!!draft
  $('#art-extra summary').textContent=paid?'OpenAI로 그리기 · 유료':'다른 방법으로 그리기'
}
async function loadOptions(){
  const gen=artGeneration
  const result=await api('cover/options')
  if(gen!==artGeneration||!result)return
  authorization=result
  text('#art-key',!result.key?'사용하려면 Jetson에서 portrait_api.py key로 별도 키를 설치하세요.':
    result.permitted?'다른 각도도 참고해 새 그림 한 장을 그려요. 한 번만 허용돼 있어요.':
    'Jetson에서 portrait_api.py allow로 한 번 허용한 뒤 이 창을 다시 여세요.')
  syncActions()
}
function resetPreview(){
  clearDraft()
  $('#art-consent').checked=false
  previewCover()
  syncActions()
}
on('#use-painter','change',resetPreview)
on('#art-consent','change',syncActions)

function renderStrip(){
  const strip=$('#references')
  strip.replaceChildren()
  text('#photo-count',references.length+' / 6')
  text('#pose-help',references.length?'그림으로 남길 자세를 눌러 기준 사진을 바꿔 보세요.':
    '한 마리가 선명하게 보이는 전신과 얼굴 사진을 골라 주세요. 한 장당 8 MiB까지 담을 수 있어요.')
  for(const [i,ref] of references.entries()){
    const cell=node('div',''),pick=node('button',''),photo=node('img','')
    photo.src=ref.url;photo.alt='사진 '+(i+1)
    pick.setAttribute('aria-label',(i+1)+'번 사진을 기준으로')
    pick.setAttribute('aria-pressed',ref===chosen)
    pick.append(photo,node('span',ref===chosen?'기준 사진':(i+1)+'번'))
    pick.onclick=()=>{
      if(chosen===ref)return
      chosen=ref
      renderStrip()
      strip.children[i].firstChild.focus({preventScroll:true})
    }
    const del=node('button','','discard')
    del.setAttribute('aria-label',(i+1)+'번 사진 빼기')
    del.append(icon('close'))
    del.onclick=()=>{
      references.splice(i,1)
      URL.revokeObjectURL(ref.url)
      if(chosen===ref)chosen=references[0]
      renderStrip()
    }
    cell.append(pick,del)
    strip.append(cell)
  }
  for(const btn of $$('#cover-grid button')){
    btn.setAttribute('aria-pressed',references.some(r=>r.id===Number(btn.dataset.id)))
  }
  resetPreview()
}
function addReference(blob,id){
  if(references.length>=6)return '사진은 최대 6장까지 선택할 수 있어요.'
  if(!['image/jpeg','image/png','image/webp'].includes(blob.type))return 'JPG, PNG, WebP 사진을 골라 주세요.'
  if(blob.size>8*1048576)return '8 MiB 이하 사진을 골라 주세요.'
  if(references.some(r=>id?r.id===id:!r.id&&r.blob.name===blob.name&&
     r.blob.size===blob.size&&r.blob.lastModified===blob.lastModified))return '이미 담은 사진이에요.'
  references.push({blob,id,url:URL.createObjectURL(blob)})
  chosen=chosen||references[0]
}
on('#cover-files','change',e=>{
  const files=Array.from(e.target.files)
  e.target.value=''
  if(!files.length||drawing)return
  if(placeEditor.active)return placeEditor.render(files[0])
  const warnings=new Set()
  const count=references.length
  for(const f of files){
    const error=addReference(f)
    if(error)warnings.add(error)
  }
  if(references.length!==count)renderStrip()
  if(warnings.size)toast([...warnings].join(' '))
})
on('#from-album','click',()=>{
  const pane=$('#cover-library'), list=$('#cover-grid'),place=placeEditor.active
  pane.hidden=!pane.hidden
  if(pane.hidden)return
  list.replaceChildren()
  for(const item of data.memories.filter(m=>m.photo&&!m.duration)){
    const button=node('button',''),img=node('img','')
    button.dataset.id=item.id
    if(!place)button.setAttribute('aria-pressed',references.some(r=>r.id===item.id))
    img.src='/api/memories/'+item.id+'/photo?size=small'
    img.alt=item.title
    img.loading='lazy'
    button.append(img,icon('plus'))
    button.onclick=async()=>{
      const pos=place?-1:references.findIndex(r=>r.id===item.id)
      if(pos!==-1){$('#references').children[pos].lastChild.click();return}
      if(!place&&references.length>=6)return toast('최대 여섯 장까지 담을 수 있어요.')
      const gen=artGeneration
      button.disabled=true
      try{
        const res=await fetch('/api/memories/'+item.id+'/photo',{cache:'no-store'})
        if(res.status===401){clearSession();return}
        if(!res.ok)throw Error()
        const photo=await res.blob()
        if(gen!==artGeneration||drawing||!button.isConnected||placeEditor.active!==place||(place&&pane.hidden))return
        if(place)return await placeEditor.render(photo)
        const error=addReference(photo,item.id)
        if(error)toast(error);else renderStrip()
      }catch{if(gen===artGeneration)toast('사진을 불러오지 못했어요.')}
      finally{button.disabled=drawing}
    }
    list.append(button)
  }
  if(!list.children.length)list.append(node('p','앨범에 사진이 없어요. 이 기기에서 사진을 선택해 주세요.','hint'))
})
on('#end-library','click',()=>$('#cover-library').hidden=true)

$$('[data-cover]').forEach(b=>b.onclick=()=>{
  closePreview()
  // A native dialog close event can still be queued if the editor reopens immediately.
  if(!painter.hidden)releaseArt()
  baseCover=data.cover.revision
  placeEditor.start()
  dialog('painting','첫 화면 꾸미기')
  currentView()
  renderStrip()
  text('#art-key','설정을 확인하고 있어요.')
  loadOptions().catch(e=>toast(e.message))
})
on('#render-art','click',async()=>{
  const paid=$('#use-painter').checked, gen=artGeneration
  if(drawing||!chosen)return
  if(paid&&(!$('#art-consent').checked||!authorization?.permitted||
    !confirm('지금 선택한 사진 '+references.length+'장을 OpenAI에 전송하고 유료 그림 한 장을 만들까요?')))return
  const form=new FormData()
  form.set('pose',String(references.indexOf(chosen)))
  form.set('method',paid?'openai':'local')
  if(paid)form.set('consent','openai-portrait-paid')
  for(const ref of references)form.append('photos',ref.blob,'reference')
  drawing=true
  $('#cover-library').hidden=true
  syncActions()
  text('#form-error','')
  text('#art-result',paid?'새 그림을 그리고 있어요. 몇 분 정도 걸릴 수 있어요.':'강아지의 윤곽과 털색을 살펴보고 있어요.')
  try{
    const response=await api('cover/render',form)
    if(!response||gen!==artGeneration)return
    const blob=await response.blob()
    if(gen!==artGeneration)return
    if(blob.type!=='image/png')throw Error('그림을 읽지 못했어요.')
    draft={url:URL.createObjectURL(blob),blob}
    const skipped=response.headers.get('X-Skipped-Photos')
    text('#art-result',skipped?skipped+'번 사진은 윤곽이 흐려서 제외했어요. 그림을 확인해 주세요.':
      '마음에 드시면 첫 화면에 적용해 주세요. 기준 사진을 바꾸면 이 미리보기는 사라져요.')
    $('#save-png').href=draft.url
    previewCover()
    modal.scrollTo(0,0)
  }catch(error){
    if(gen===artGeneration){text('#art-result','');toast(error.message)}
  }finally{
    if(gen===artGeneration){
      drawing=false
      if(paid){
        $('#use-painter').checked=$('#art-consent').checked=false
        $('#art-extra').open=false
        authorization=null
        loadOptions().catch(e=>toast(e.message))
      }
      syncActions()
    }
  }
})
async function saveCover(clear){
  if(drawing||(!clear&&!draft))return
  if(clear&&!confirm('내 그림을 지우고 기본 말티즈 그림으로 바꿀까요? 앨범 사진은 그대로 남아요.'))return
  const form=new FormData(),gen=artGeneration
  form.set('revision',baseCover)
  if(!clear)form.set('art',draft.blob,'portrait.png')
  drawing=true
  syncActions()
  try{
    const result=clear?await api('cover',{revision:baseCover},'DELETE'):await api('cover',form)
    if(!result||gen!==artGeneration)return
    releaseArt()
    modal.close()
    await refresh()
    if(!data)return
    if($('#today').hidden)location.hash='today'
    toast(clear?'기본 그림으로 돌아왔어요.':'첫 화면에 그림을 걸었어요.')
  }finally{if(gen===artGeneration){drawing=false;syncActions()}}
}
on('#apply-art','click',()=>saveCover(false))
on('#default-art','click',()=>saveCover(true))
