'use strict'
// Ephemeral, screen-only expressions. This module has no motor or network interface.
;(() => {
  const labels = {
    idle:'쉬는 중', happy:'반가움', love:'애정', comfort:'위로', curious:'귀 기울이기',
    stretch:'아침 기지개', nap:'낮잠', sleep:'밤잠', party:'기념일'
  }
  const choices = Object.freeze(Object.entries(labels).slice(1).map(([key,label]) => Object.freeze({key,label})))
  const prefs = {emotions:true, rhythm:true, anniversary:true}
  const activities = new Map([
    ['pet','love'],['touch','love'],['greet','happy'],['arrive','happy'],
    ['face','curious'],['look','curious']
  ])

  // Keep the user's words out of both the DOM decorations and the state.
  function expression(text) {
    const words = text.normalize('NFC').replace(/\s+/gu,'')
      .replace(/안(?:힘들|슬퍼|아파|피곤)|(?:힘들|슬프|아프|외롭|피곤하|우울하)지않|걱정(?:하지)?마/gu,'')
    if (/힘들|힘든|지쳤|지쳐|피곤|속상|슬프|슬퍼|슬펐|슬픈|그리워|그립|울적|위로|아프|아파|걱정|우울|외롭|외로워|쓸쓸|무서|화났|힘겨|괴로|괴롭|답답|눈물|스트레스|싫어|실패|안좋|좋지않|좋지못|기쁘지않|행복하지않|못했|보고싶어도|[ㅠㅜ😢😭😔]/u.test(words)) return 'comfort'
    if (/사랑|고마|감사|보고싶|안아|귀여|귀엽|예뻐|이뻐|쓰담|쓰다듬|[♥♡❤🥰💕]/u.test(words)) return 'love'
    if (/신나|신났|신난|행복|기쁘|기뻐|기뻤|즐거|좋아|좋은|좋았|재밌|산책|놀자|반가|축하|안녕|다녀왔|해냈|합격|성공|[😊😆🎉]/u.test(words)) return 'happy'
    return 'curious'
  }

  // The family clock comes from the dashboard, including on a travelling phone.
  function timeOfDay(clock) {
    if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(clock)) return 'idle'
    const hour = Number(clock.slice(0,2))
    if (hour >= 22 || hour < 5) return 'sleep'
    if (hour >= 13 && hour < 15) return 'nap'
    return hour < 10 ? 'stretch' : 'idle'
  }

  // Only static drawing commands are interpolated here. Album titles use textContent below.
  const sparkle = '<path d="M19 13Q21 29 34 30Q22 30 20 47Q18 31 6 31Q18 28 19 13Z" fill="#ffda78" stroke="#aa6128"/><path d="M39 4Q40 13 47 14Q40 15 39 24Q37 15 31 14Q38 12 39 4Z" fill="#fff4b6" stroke="#ba7336"/>'
  const heart = '<path d="M30 43C16 39 0 25 8 15C13 7 22 13 24 17C28 4 42 5 43 17Q45 26 30 43Z" fill="#ed795e" stroke="#883e32"/><path d="M12 20q0-4 4-4" stroke="#fff5de" stroke-width="3.3"/>'
  const nap = '<path d="M26 30l13 1-13 11 14 1M11 12l16-4-13 19 18-5" stroke="#435770" stroke-width="4"/>'
  const drawings = {
    happy:sparkle,
    cake:'<path d="M5 45h42" stroke="#6b5342" stroke-width="3"/><path d="M10 25h32v18H10Z" fill="#ffd687" stroke="#785640"/><path d="M9 30q4 4 8 0q4 6 9 0q5 6 10 0q4 4 7 0v-5q0-6-6-6H15q-6 0-6 6Z" fill="#fff6dc" stroke="#785640"/><path d="M26 18v-5" stroke="#e46443" stroke-width="4"/><path d="M26 2q-7 8 0 8q6-1 0-8Z" fill="#ffbe52" stroke="#c5722d"/>',
    family:'<g transform="translate(0 -4) scale(.86)">'+heart+'</g><path d="M40 48q-9 0-9-5q3-9 10-9q8 2 7 8q-1 6-8 6Z" stroke="#815037" fill="#ffdc9b"/><path d="M29 32l1 1M35 27v1M42 26v1M48 29v1" stroke="#815037" stroke-width="4"/>',
    love:heart,
    comfort:'<g transform="translate(8 2) scale(.74)">'+heart+'</g><path d="M5 29Q10 44 30 44Q45 41 47 31M13 43Q23 50 32 48" stroke="#466953" stroke-width="3"/>',
    curious:'<path d="M13 18C13 3 36 2 36 15C36 24 24 23 25 32M26 42h.3" stroke="#364a51" stroke-width="6"/>',
    stretch:'<path d="M6 37q19 -3 40 -1M10 43l27-1M25 5l1 7M6 16l5 5M44 13l-4 6" stroke="#a35a23" stroke-width="3"/><path d="M14 36C11 15 37 13 38 36Z" fill="#ffd586" stroke="#a35a23"/>',
    nap,
    sleep:'<path d="M23 6C-8 17 13 56 38 39C20 40 14 16 23 6Z" stroke="#956741" fill="#ffdc88"/><path d="M31 13l12-2-11 14 13-2" stroke="#495576" stroke-width="3.5"/>',
    party:'<path d="M6 45L14 18Q30 21 33 34Z" fill="#f6b257" stroke="#8a552d"/><path d="M12 26l13 10M9 36l6 5" stroke="#fffbdf" stroke-width="4"/><path d="M26 18q-5-11 3-12M32 23q8-13 14-9M37 29q8-3 10 2" stroke="#ce563c" stroke-width="3"/><path d="M13 9l2 2M39 5l-1 2M44 41l-4-1" stroke="#447560" stroke-width="4"/>'
  }
  const flags = '<path d="M-6 -3Q159 47 342 -6" stroke="#936443"/><g stroke="#83583d" stroke-width="1.4">' +
    '<path d="M11 2L39 9L19 34Z" fill="#dc6d50"/><path d="M55 12L85 17L65 45Z" fill="#ffc86e"/>' +
    '<path d="M101 19L130 21L113 49Z" fill="#6ba390"/><path d="M148 21L178 21L164 52Z" fill="#e88975"/>' +
    '<path d="M195 21L224 18L214 49Z" fill="#ffe5ab"/><path d="M242 16L271 12L261 44Z" fill="#6ba390"/>' +
    '<path d="M287 8L316 2L309 34Z" fill="#dc6d50"/></g><path d="M13 10L31 15M69 23l-1 2M109 27l12 1M202 28l15-2M296 14l18-4" stroke="#fff4d8" stroke-width="3"/>'

  let decor
  function paint(state,title) {
    if (!decor) {
      const scene = document.querySelector('.landscape')
      if (!scene) return
      const emote = document.createElement('span'), garland = document.createElement('span')
      const note = document.createElement('span')
      emote.className='life-emote'
      emote.setAttribute('role','img')
      garland.className='life-garland'
      garland.setAttribute('aria-hidden','true')
      garland.innerHTML='<svg viewBox="0 0 336 56">'+flags+'</svg>'
      scene.prepend(garland,emote)
      const date = scene.querySelector('#date')
      if (date) {
        const line = document.createElement('div')
        line.className='life-date'
        date.before(line)
        note.className='life-occasion'
        line.append(date,note)
      }
      decor={emote,garland,note}
    }
    const {emote,garland,note} = decor
    garland.hidden=note.hidden=!state.celebrate
    note.textContent=title
    note.title=title
    emote.hidden=state.key==='idle'
    emote.setAttribute('aria-label',state.label)
    let icon=drawings[state.key]
    if (state.key==='party' && !state.preview) {
      if (/생일|태어난|탄생/.test(title)) icon=drawings.cake
      else if (/첫|처음|입양|가족|만난/.test(title)) icon=drawings.family
    }
    emote.innerHTML=icon?'<svg aria-hidden="true" viewBox="0 0 52 52">'+icon+'</svg>':''
  }

  const empty = () => ({key:'idle',label:labels.idle,since:performance.now(),celebrate:false,preview:false})
  let view = Object.freeze(empty())
  let day='', clock='', quiet=false, occasion='', title='', morningSeen='', partySeen=''
  let action, timer
  const refresh = (restart=false) => {
    const key = action?.key || (day && prefs.rhythm && !quiet && ['nap','sleep'].includes(clock) ? clock : 'idle')
    const preview = action?.kind==='preview'
    const nextTitle = preview ? (key==='party'?'기념일 미리보기':'') : (prefs.anniversary && !quiet ? occasion : '')
    const changed = restart || key!==view.key || preview!==view.preview
    if (!changed && title===nextTitle) return view
    title=nextTitle
    view=Object.freeze({key,label:labels[key],since:changed?performance.now():view.since,celebrate:!!title,preview})
    paint(view,title)
    window.dispatchEvent(new CustomEvent('momo-life',{detail:view}))
    return view
  }
  function clear() {
    clearTimeout(timer)
    action=null
  }
  function start(kind,key,duration) {
    clear()
    action={kind,key}
    timer=setTimeout(() => {clear();refresh()},duration)
    return refresh(true)
  }

  function update(data) {
    const r=data.routines
    if ((day!==r.today || (!quiet && r.quiet)) && action) clear()
    day=r.today
    quiet=!!r.quiet
    clock=timeOfDay(r.clock)
    const today=!r.manual_only && data.occasions?.find(e=>e.days===0 && e.date===day)
    const memory=today && data.memories?.find(m=>m.id===today.id)
    occasion=memory ? memory.title || '오늘의 기념일' : ''
    if (action?.kind==='anniversary' && !occasion) clear()
    if (action?.kind==='rhythm' && clock!=='stretch') clear()
    if (day && !quiet && !action) {
      if (prefs.anniversary && occasion && partySeen!==day && clock!=='sleep' && clock!=='nap') {
        partySeen=day
        return start('anniversary','party',8000)
      }
      if (prefs.rhythm && clock==='stretch' && morningSeen!==day) {
        morningSeen=day
        return start('rhythm','stretch',6000)
      }
    }
    return refresh()
  }
  function react(key) {
    if (!day || !key || quiet || !prefs.emotions) return view
    return start('emotions',key,key==='comfort'?7500:5000)
  }
  function activity(name) {
    const key=activities.get(name)
    if (key==='curious' && view.key!=='idle') return view
    const next=react(key)
    if(!quiet&&prefs.emotions&&key&&action?.kind==='emotions')action.motion=true
    return next
  }
  function endActivity(){
    if(action?.motion){clear();refresh()}
  }
  function message(text) {
    return typeof text==='string' && text.trim() ? react(expression(text)) : view
  }
  function configure(changes) {
    for (const name of Object.keys(prefs)) {
      if (typeof changes?.[name]==='boolean') prefs[name]=changes[name]
    }
    if (action && prefs[action.kind]===false) clear()
    return refresh()
  }
  function preview(key) {
    if (key==null || key==='idle') {
      if (action?.kind==='preview') clear()
      return refresh()
    }
    if (!choices.some(choice=>choice.key===key)) return view
    return start('preview',key,8000)
  }
  window.addEventListener('momo-logout',()=>{
    clear()
    day=clock=occasion=partySeen=morningSeen=''
    quiet=false
    refresh()
  })
  window.MomoLife={update,configure,message,activity,endActivity,preview,choices,state:()=>view}
})()
