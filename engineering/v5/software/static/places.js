'use strict'
// Use the cover editor's shared photo chooser. Each mode submits just its own draft.
const placeEditor=(()=>{
  let active=false, scene=null, version
  const source=$('#painting .photo-source'),heading=source.querySelector('h3')
  const choices=node('div','','cover-modes')
  choices.setAttribute('role','group')
  choices.setAttribute('aria-label','꾸밀 부분')
  const dog=node('button','반려견'),place=node('button','장소 배경')
  dog.id='dog-mode'
  place.id='place-mode'
  choices.append(dog,place)
  source.before(choices)
  const title=node('h3','장소 사진')
  heading.after(title)
  const hint=node('p','자주 걷던 길이나 집 사진 한 장을 골라 주세요. 기기 안에서 그림으로 바꿔요. 가로로 찍은 사진이 잘 맞아요.','hint')
  $('#pose-help').after(hint)

  const dogPanel=node('div','','dog-panel')
  $('#references').before(dogPanel)
  while(dogPanel.nextElementSibling)dogPanel.append(dogPanel.nextElementSibling)
  const placePanel=node('div','','place-panel')
  const info=node('p','','hint')
  info.setAttribute('role','status')
  info.id='place-status'
  const actions=node('div','','portrait-actions')
  const cancel=node('button','미리보기 취소'),reset=node('button','사계절 그림으로'),apply=node('button','배경 적용','primary')
  cancel.id='cancel-place'
  reset.id='default-place'
  apply.id='apply-place'
  actions.append(cancel,reset,apply)
  placePanel.append(info,actions)
  painter.append(placePanel)

  function discard(){
    if(scene)URL.revokeObjectURL(scene.url)
    scene=null
    info.textContent=''
  }
  function sync(){
    dog.disabled=place.disabled=drawing
    if(!active)return
    $('#cover-files').disabled=drawing
    apply.disabled=cancel.disabled=reset.disabled=drawing
    cancel.hidden=apply.hidden=!scene
    reset.hidden=!!scene||!data.place.custom
    actions.hidden=!scene&&!data.place.custom
    if(!drawing)info.textContent=scene?
      '계절과 시간대를 바꿔 색감을 확인해 보세요. 적용하면 연결된 모든 기기에 보입니다.':
      data.place.custom?'이 장소의 빛과 색이 계절과 시간에 따라 바뀌어요.':'지금은 사계절 그림을 사용하고 있어요.'
  }
  function mode(next){
    active=next
    dog.setAttribute('aria-pressed',!active)
    place.setAttribute('aria-pressed',active)
    title.hidden=hint.hidden=placePanel.hidden=!active
    heading.hidden=$('#pose-help').hidden=dogPanel.hidden=active
    $('#cover-files').multiple=!active
    $('#cover-library').hidden=true
    $('#cover-grid').replaceChildren()
  }
  function switchTo(next){
    if(next===active||drawing)return
    if((draft||scene)&&!confirm('아직 적용하지 않은 그림이 사라져요. 다른 부분을 꾸밀까요?'))return
    clearDraft()
    discard()
    $('#art-consent').checked=false
    mode(next)
    previewCover()
    syncActions()
  }
  function background(preview){
    if(preview&&active&&scene)return scene.url
    return data.place.custom?'/api/place/image?v='+encodeURIComponent(data.place.revision):null
  }
  async function render(photo){
    if(!active||drawing)return
    if(photo.size>8*1048576)return toast('8 MiB 이하 사진을 골라 주세요.')
    if(!['image/jpeg','image/png','image/webp'].includes(photo.type))return toast('JPG, PNG, WebP 사진을 골라 주세요.')
    const form=new FormData(),gen=artGeneration
    form.set('photo',photo,'place')
    drawing=true
    $('#cover-library').hidden=true
    text('#form-error','')
    info.textContent='배경을 그리고 있어요…'
    syncActions()
    try{
      const res=await api('place/render',form)
      if(gen!==artGeneration||!res)return
      const blob=await res.blob()
      if(gen!==artGeneration)return
      if(blob.type!=='image/jpeg')throw Error('배경을 읽을 수 없어요.')
      discard()
      scene={blob,url:URL.createObjectURL(blob)}
      previewCover()
      modal.scrollTo(0,0)
    }catch(err){
      if(gen===artGeneration)toast(err.message)
    }finally{
      if(gen===artGeneration){drawing=false;syncActions()}
    }
  }
  async function save(clear){
    if(!active||drawing||(!clear&&!scene))return
    if(clear&&!confirm('현재 장소 배경을 지우고 기본 사계절 그림으로 돌아갈까요? 앨범의 사진은 그대로 남아요.'))return
    const gen=artGeneration,form=new FormData()
    form.set('revision',version)
    if(!clear)form.set('art',scene.blob,'place.jpg')
    drawing=true
    syncActions()
    try{
      const response=clear?await api('place',{revision:version},'DELETE'):await api('place',form)
      if(gen!==artGeneration||!response)return
      releaseArt()
      modal.close()
      await refresh()
      if(!data)return
      if($('#today').hidden)location.hash='today'
      toast(clear?'사계절 그림으로 돌아왔어요.':'새 배경을 적용했어요.')
    }finally{
      if(gen===artGeneration){drawing=false;syncActions()}
    }
  }
  dog.onclick=()=>switchTo(false)
  place.onclick=()=>switchTo(true)
  cancel.onclick=()=>{
    discard()
    text('#form-error','')
    previewCover()
    sync()
  }
  on('#apply-place','click',()=>save(false))
  on('#default-place','click',()=>save(true))
  mode(false)
  return {
    get active(){return active},
    start(){version=data.place.revision;mode(false)},
    release(){discard();mode(false)},
    background,sync,render
  }
})()
