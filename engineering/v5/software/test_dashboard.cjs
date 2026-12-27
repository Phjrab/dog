// Optional end-to-end test. Run in software/ with a local Chromium and playwright-core.
// Starts only a loopback server with an empty, private, disposable album.
const {chromium}=require('playwright-core')
const {execFileSync,spawn}=require('node:child_process')
const {mkdtempSync,rmSync}=require('node:fs')
const {tmpdir}=require('node:os')
const {join}=require('node:path')
const {once}=require('node:events')
const assert=require('node:assert/strict')

async function check(){
  const folder=mkdtempSync(join(tmpdir(),'momo-ui-'))
  const env={...process.env,MALTESE_HOME:folder}
  const py='.venv/bin/python',port=19868
  let server,browser
  const errors=[]
  try{
    const pin=execFileSync(py,['-B','server.py','pair'],{env,encoding:'utf8'}).trim().slice(-8)
    server=spawn(py,['-B','server.py','serve','--port',String(port)],{env})
    const origin='http://127.0.0.1:'+port
    const ready=new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(Error('Startup timeout')),10000)
      server.once('exit',()=>{clearTimeout(timer);reject(Error('Server exited'))})
      server.stderr.on('data',chunk=>{
        if(chunk.toString().includes('Booting worker')){clearTimeout(timer);resolve()}
      })
    })
    await ready
    browser=await chromium.launch({headless:true,executablePath:process.env.MOMO_CHROME})
    const page=await browser.newPage({viewport:{width:390,height:844}})
    page.setDefaultTimeout(8000)
    page.on('pageerror',err=>errors.push(err.message))
    await page.route('**/*',route=>{
      if(route.request().url().startsWith(origin+'/'))return route.continue()
      errors.push('Non-local request')
      return route.abort()
    })
    const visible=selector=>page.waitForSelector(selector)
    const ask=async(q,expected)=>{
      await page.fill('#ask input',q)
      await page.click('#ask button')
      await visible('#ask button:enabled')
      assert.ok((await page.textContent('#reply-text')).includes(expected))
    }
    await page.goto(origin)
    await page.fill('#pin',pin)
    await page.click('#pair-form button')
    await page.click('#customize')
    await page.setInputFiles('#cover-files',['examples/dog0.jpg','examples/dog1.jpg'])
    await page.click('#render-art')
    await page.waitForSelector('#apply-art',{timeout:30000})
    const proof=page.locator('.proof .painted-dog')
    const first=await proof.getAttribute('src')
    await page.locator('#references [aria-pressed=false]').click()
    assert.ok(await page.locator('#apply-art').isHidden())
    await page.click('#render-art')
    await page.waitForSelector('#apply-art',{timeout:30000})
    await proof.evaluate(img=>img.decode())
    assert.notEqual(await proof.getAttribute('src'),first)
    for(const season of ['spring','summer','autumn','winter']){
      await page.selectOption('#season',season)
      for(const period of ['morning','day','dusk','night']){
        await page.selectOption('#light',period)
        const panel=page.locator('.proof .panorama')
        await panel.evaluate(img=>img.decode())
        assert.ok((await panel.getAttribute('src')).endsWith(season+'-'+period+'.webp'))
      }
    }
    await page.click('#apply-art')
    await visible('.landscape .painted-dog[src*="cover/image"]')
    await page.reload()
    await visible('.landscape .painted-dog[src*="cover/image"]')
    await page.click('#customize')
    page.once('dialog',dialog=>dialog.accept())
    await page.click('#default-art')
    await visible('.landscape .painted-dog[src*="maltese.webp"]')
    await page.click('#dates [data-add]')
    await page.fill('#upload [name=title]','함께한 첫날')
    await page.check('#upload [name=favorite]')
    await page.click('#upload .primary')
    await visible('#recent .heart[aria-pressed=true]')
    await ask('오늘 무슨 날이야?','함께한 첫날')
    await page.click('#reset-talk')
    await page.click('.quiet-link')
    await page.check('[name=manual_only]')
    await page.check('[name=quiet_now]')
    await page.click('#routines button')
    await visible('#pick-one')
    await page.reload()
    await visible('#speak:disabled')
    assert.ok(await page.isHidden('#picks'))
    await ask('오늘 무슨 날이야?','앨범에서')
    await page.click('#pick-one')
    await page.click('.album-nav [href="#anniversaries"]')
    await page.click('#shelf .memory')
    await page.click('#retell')
    await ask('오늘 무슨 날이야?','함께한 첫날')
    await page.click('#reset-talk')
    await ask('오늘 무슨 날이야?','앨범에서')
    for(const section of ['today','memories','studio','devices']){
      await page.click('nav [href="#'+section+'"]')
      await visible('#'+section)
      for(const width of [320,390,768,781,1024,1360]){
        await page.setViewportSize({width,height:844})
        assert.ok(await page.evaluate(()=>innerWidth===document.documentElement.scrollWidth),
                  section+' overflow '+width)
      }
    }
    assert.deepEqual(errors,[])
    console.log('Dashboard OK')
  }finally{
    if(browser)await browser.close()
    if(server&&server.exitCode===null&&!server.signalCode){
      const exited=once(server,'exit')
      server.kill('SIGTERM')
      await exited
    }
    rmSync(folder,{recursive:true,force:true})
  }
}
check().catch(error=>{console.error(error);process.exitCode=1})
