// Run with node test_life.cjs. Simulated Jetson wall time is independent of the browser clock.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const vm=require('node:vm')
const path=require('node:path')
const program=fs.readFileSync(path.join(__dirname,'static/life.js'),'utf8')
const date='2028-02-29', later='2028-03-01'
const title='<img src=x onerror=alert(1)> 첫 만남'
function testPage() {
  let at=0,timer,callback
  const events=[],listeners={}
  const dom={child(){},prepend(...el){this.decor=el},querySelector(){return {before(){}}}}
  const page={
    setTimeout(fn,duration){callback=fn;timer=at+duration;return timer},
    clearTimeout(id){if(id===timer)timer=undefined},
    performance:{now:()=>at},
    document:{
      querySelector(){return dom},
      createElement(){return {setAttribute(){},append(date,note){dom.note=note}}}
    },
    window:{
      dispatchEvent(e){events.push(e.detail)},
      addEventListener(name,fn){listeners[name]=fn}
    },
    CustomEvent:class {constructor(name,{detail}){this.detail=detail}}
  }
  // No fetch, storage, microphone, DOM input, or control interface.
  vm.runInNewContext(program,page)
  const life=page.window.MomoLife
  function update(clock='11:20',opts={},occasion=false,eventTitle=title){
    const today=opts.today||date
    return life.update({
      routines:{today,clock,...opts},
      occasions:occasion?[{id:45,date:today,days:0}]:[{id:45,date:later,days:1}],
      memories:[{id:45,title:eventTitle}]
    })
  }
  function tick(ms){
    at+=ms
    if (timer<=at)callback()
    return life.state()
  }
  return {life,update,tick,events,dom,logout:()=>listeners['momo-logout']()}
}

{
  const {life,update,tick,events}=testPage()
  assert.equal(update('04:59').key,'sleep')
  assert.equal(update('05:00').key,'stretch')
  const since=life.state().since
  tick(3500)
  assert.equal(update('05:00').since,since)
  assert.equal(events.length,2)
  assert.equal(tick(2500).key,'idle')
  assert.equal(update('09:59').key,'idle')
  assert.equal(update('12:59').key,'idle')
  assert.equal(update('13:00').key,'nap')
  assert.equal(update('14:59').key,'nap')
  assert.equal(life.activity('face').key,'nap')
  assert.equal(life.activity('touch').key,'love')
  assert.equal(tick(5000).key,'nap')
  assert.equal(update('15:00').key,'idle')
  assert.equal(update('21:59').key,'idle')
  assert.equal(update('22:00').key,'sleep')
  assert.equal(update('23:59').key,'sleep')
  assert.equal(update('00:00',{today:later}).key,'sleep')
  assert.equal(update('05:01',{today:later}).key,'stretch')
  assert.equal(update('10:00',{today:later}).key,'idle')
  assert.equal(update('24:00').key,'idle')
}

{
  const {life,update,tick,logout,events}=testPage()
  update()
  for (const [question,key] of [
    ['너무 고마워','love'],['오늘도 사랑해','love'],['우리 같이 산책 갈까?','happy'],
    ['너무 힘든 날이었어','comfort'],['기분이 안 좋아','comfort'],['좋은 일도 있었지만 많이 지쳤어','comfort'],
    ['사랑해. 오늘따라 눈물이 난다','comfort'],['오늘은 안 힘들어, 신나!','happy'],
    ['이거 기억나?','curious'],['오늘은 ㅠㅠ','comfort'],['이젠 아프지 않아. 다행이야.','curious']
  ]) {
    const state=life.message(question)
    assert.equal(state.key,key,question)
    assert(!JSON.stringify(events).includes(question))
  }
  assert.equal(life.activity('arrive').key,'happy')
  assert.equal(life.activity('pet').key,'love')
  assert.equal(life.activity('face').key,'love')
  assert.equal(tick(5000).key,'idle')
  assert.equal(life.activity('look').key,'curious')
  assert.equal(life.configure({emotions:false}).key,'idle')
  assert.equal(life.message('사랑해').key,'idle')
  assert.equal(life.activity('greet').key,'idle')
  assert.equal(update('01:05').key,'sleep')
  assert.equal(life.configure({rhythm:false}).key,'idle')
  logout()
  assert.equal(life.configure({rhythm:true,emotions:true}).key,'idle')
  assert.equal(life.activity('greet').key,'idle')
}

{
  const {life,update,tick,dom,logout}=testPage()
  assert.equal(update('11:15',{manual_only:true},true).celebrate,false)
  assert.equal(update('11:15',{quiet:true},true).key,'idle')
  assert.equal(life.message('신난다').key,'idle')
  assert.equal(update('11:15',{},true).key,'party')
  assert.equal(dom.note.textContent,title)
  assert.equal(dom.note.innerHTML,undefined)
  assert.equal(dom.decor[0].hidden,false)
  const firstArt=dom.decor[1].innerHTML
  assert(!firstArt.includes(title))
  update('11:15',{},true,'솜이 생일')
  assert.notEqual(dom.decor[1].innerHTML,firstArt)
  assert.equal(dom.note.title,'솜이 생일')
  assert.equal(tick(8000).key,'idle')
  assert.equal(update('11:16',{},true).celebrate,true)
  assert.equal(life.activity('pet').key,'love')
  assert.equal(life.state().celebrate,true)
  assert.equal(update('11:16',{manual_only:true},true).celebrate,false)
  assert.equal(dom.note.textContent,'')
  assert.equal(dom.note.title,'')
  assert.equal(update('11:16',{quiet:true},true).key,'idle')
  assert.equal(update('11:16',{},true).key,'idle')
  assert.equal(life.configure({anniversary:false}).celebrate,false)
  assert.equal(life.configure({anniversary:true}).celebrate,true)
  assert.equal(update('11:16',{},false).celebrate,false)
  update('23:30',{},true)
  assert.equal(life.state().key,'sleep')
  logout()
  assert.equal(dom.note.title,'')
  assert.equal(dom.decor[0].hidden,true)
  assert.equal(dom.decor[1].hidden,true)
}

{
  const {life,update,tick}=testPage()
  update('14:40')
  assert.equal(life.choices.length,8)
  for (const {key,label} of life.choices){
    const v=life.preview(key)
    assert.equal(v.key,key)
    assert.equal(v.label,label)
    assert.equal(v.preview,true)
    assert.equal(v.celebrate,key==='party')
    tick(4000)
    assert.equal(update('14:40').since,v.since)
    assert.equal(tick(3999).preview,true)
    assert.equal(tick(1).key,'nap')
    assert.equal(life.state().preview,false)
  }
  assert.equal(life.preview('__proto__').preview,false)
  life.preview('party')
  assert.equal(life.preview(null).key,'nap')
  assert.equal(life.preview('party').preview,true)
  assert.equal(update('14:41',{quiet:true}).preview,false)
  assert.equal(life.preview('nap').preview,true)
  assert.equal(tick(8000).key,'idle')
}

{
  const {life,update}=testPage()
  update('11:45')
  life.activity('greet')
  assert.equal(life.state().key,'happy')
  life.endActivity()
  assert.equal(life.state().key,'idle')
  life.message('고마워')
  life.endActivity()
  assert.equal(life.state().key,'love')
}

console.log('Dashboard expressions, daily rhythms, anniversary privacy, quiet hours, preview & logout OK')
