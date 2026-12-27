// End-to-end regression with a fresh household, the real simulation process,
// and WebGL. No USB, camera, internet service, or persistent album is needed.
const {chromium}=require('playwright-core')
const {execFileSync,spawn}=require('node:child_process')
const {mkdtempSync,rmSync}=require('node:fs')
const {tmpdir}=require('node:os')
const {join}=require('node:path')
const {once}=require('node:events')
const assert=require('node:assert/strict')

async function run(){
  const home=mkdtempSync(join(tmpdir(),'momo-mirror-')),port='18963',url='http://127.0.0.1:'+port
  const env={...process.env,MALTESE_HOME:home}
  const python='.venv/bin/python',services=[]
  const service=(...args)=>{
    const app=spawn(python,['-B',...args],{env})
    app.stderr.on('data',()=>{})
    app.stdout.on('data',()=>{})
    services.push(app)
    return app
  }
  let browser
  try{
    const code=execFileSync(python,['-B','server.py','pair'],{env,encoding:'utf8'}).trim().slice(-8)
    const motor=service('motor.py','serve')
    const server=service('server.py','serve','--port',port)
    await new Promise((ok,fail)=>{
      const limit=setTimeout(()=>fail(Error('server startup timed out')),12000)
      server.stderr.on('data',c=>{if(c.toString().includes('Booting worker')){clearTimeout(limit);ok()}})
      server.once('exit',()=>{clearTimeout(limit);fail(Error('server exited'))})
    })
    browser=await chromium.launch({headless:true,executablePath:process.env.MOMO_CHROME,
      args:['--disable-background-networking','--enable-unsafe-swiftshader']})
    const page=await browser.newPage({viewport:{width:1230,height:935},locale:'ko-KR'})
    const errors=[],posts=[]
    page.setDefaultTimeout(13500)
    page.on('pageerror',e=>errors.push(e.message))
    page.on('request',r=>{
      if(!r.url().startsWith(url+'/')&&!r.url().startsWith('blob:'))errors.push('unexpected network request')
      if(r.method()==='POST')posts.push(r.url().slice(url.length))
    })
    await page.goto(url)
    // Observe actual render calls. Both renderers still draw every measured frame.
    await page.evaluate(()=>{
      const live=MomoStage
      window.observed={robot:[],dog:[]}
      MomoStage=Object.fromEntries(['robot','dog'].map(name=>[name,(...args)=>{
        const model=live[name](...args)
        return {...model,paint(pose,...rest){
          if(pose)observed[name].push(pose.slice(0,4))
          model.paint(pose,...rest)
        }}
      }]))
    })
    const click=s=>page.locator(s).first().click()
    const show=s=>page.waitForSelector(s)
    await page.fill('#pin',code)
    await click('#pair-form button')
    await show('#try-greet:enabled')
    await click('#open-life')
    for(const key of ['happy','love','comfort','curious','stretch','nap','sleep','party']){
      await click('[data-life='+key+']')
      await show('.with-puppy #companion')
      assert.equal(await page.evaluate(()=>MomoLife.state().key),key)
    }
    await click('#end-life')
    await page.fill('#ask input','오늘 너무 힘들었어')
    await click('#ask button')
    await page.waitForFunction(()=>MomoLife.state().key==='comfort')
    assert.ok(!posts.includes('/api/drive')&&!posts.includes('/api/simulate'))
    const initial=await page.evaluate(()=>data.presence)
    await click('#try-greet')
    await page.waitForFunction(()=>observed.dog.some(p=>p.some(v=>Math.abs(v)>.25)))
    await click('#open-pair')
    await show('#physical')
    await page.waitForFunction(()=>observed.robot.some(p=>p.some(v=>Math.abs(v)>.2)))
    await click('#shell-toggle')
    await page.waitForFunction(()=>observed.robot.filter(p=>p.some(v=>Math.abs(v)>.05)).length>=5)
    const [matched,n]=await page.evaluate(()=>{
      const {robot,dog}=observed
      return [robot.every((p,i)=>p.every((v,j)=>v===dog[dog.length-robot.length+i][j])),robot.length]
    })
    assert.ok(matched,'each side follows the same four angles')
    await click('#drive-stop')
    await page.waitForFunction(()=>document.querySelector('#pair-caption').textContent==='정지됨')
    assert.deepEqual(await page.evaluate(()=>observed.robot.at(-1)),[0,0,0,0])
    assert.equal(await page.evaluate(()=>data.presence),initial)
    await show('[data-motion=wag]:enabled')
    await click('[data-motion=wag]')
    await page.waitForFunction(()=>Math.abs(observed.robot.at(-1)[3])>1)
    const death=once(motor,'exit')
    motor.kill('SIGTERM')
    await death
    await page.waitForFunction(()=>observed.robot.at(-1).every(v=>v===0))
    await page.waitForFunction(()=>document.querySelector('#drive-mode').textContent.includes('연결 안 됨'))
    await click('nav [href="#today"]')
    await click('#customize')
    await click('#place-mode')
    await page.setInputFiles('#cover-files','examples/dog0.jpg')
    await click('#apply-place')
    await show('.landscape.custom-place .panorama[src*="/api/place/image"]')
    await page.reload()
    await show('.landscape.custom-place .panorama[src*="/api/place/image"]')
    await click('#customize')
    await click('#place-mode')
    page.once('dialog',d=>d.accept())
    await click('#default-place')
    await show('.landscape:not(.custom-place) .panorama[src*="/static/scenes"]')
    assert.equal(posts.filter(p=>p==='/api/simulate').length,1)
    assert.deepEqual(errors,[])
    console.log('Paired frames matched:',n,'· life, stop, service loss and place OK')
  }finally{
    if(browser)await browser.close()
    for(const p of services)if(p.exitCode===null&&!p.signalCode){
      const done=once(p,'exit')
      p.kill('SIGTERM')
      await done
    }
    rmSync(home,{recursive:true,force:true})
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})
