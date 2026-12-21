import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {tmpdir} from 'node:os'

const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'})
try{
 for(const width of [1200,390]){
  const mobile=width===390
  const page=await browser.newPage({viewport:{width,height:mobile?844:740},hasTouch:mobile,isMobile:mobile})
  page.setDefaultTimeout(12000)
  const errors=[]
  page.on('pageerror',e=>{errors.push(e.message);console.log(e.message)})
  // Meter the output of the effects bus independently of the system volume.
  await page.addInitScript(()=>{
    const create=AudioContext.prototype.createDynamicsCompressor
    AudioContext.prototype.createDynamicsCompressor=function(){
      const comp=create.call(this)
      const meter=this.createAnalyser()
      comp.connect(meter)
      const buffer=new Float32Array(meter.fftSize)
      window.peak=0
      setInterval(()=>{
        meter.getFloatTimeDomainData(buffer)
        window.peak=Math.max(window.peak,...buffer)
      },15)
      return comp
    }
  })
  const snap=label=>page.screenshot({path:tmpdir()+'/exhibit-'+width+'-'+label+'.png'})
  await page.goto(process.env.EXPERIENCE_URL||'http://127.0.0.1:8765/experience/')
  await page.waitForSelector('#scene[data-position]')
  const start=await page.getAttribute('#scene','data-position')
  assert.equal(await page.evaluate(()=>window.peak),undefined)
  await snap('home')
  await page.click('header [data-sound]')
  await page.waitForFunction(()=>window.peak>.01)
  await page.click('#work')
  for(let i=0;i<6;i++){
    await page.click('[data-i="'+i+'"]')
    if(i===1)assert.match(await page.textContent('#ride-switch'),/Roadster/)
    if(i===3)assert.match(await page.textContent('#ride-switch'),/Roadster/)
    await page.click('#run')
    if(!mobile || i===0 || i===3)await snap(i)
    await page.click('#run')
    assert.equal(await page.getAttribute('#demo','data-stage'),'success')
    assert.equal(await page.getAttribute('#scene','data-position'),start)
    assert.ok(await page.evaluate(()=>document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth+1))
    await page.click('#again')
    assert.equal(await page.getAttribute('#demo','data-stage'),'start')
    await page.click('#run')
    await page.click('#alt')
    assert.equal(await page.textContent('#run'),'Try again')
    assert.equal(await page.getAttribute('#demo','data-stage'),[0,1,3].includes(i)?'fault':'success')
    await page.click('#all')
  }
  console.log(width,'six scenarios passed, peak',await page.evaluate(()=>window.peak))
  await page.click('dialog [data-sound]')
  await page.waitForTimeout(400)
  await page.evaluate(()=>window.peak=0)
  await page.click('#close')
  await page.click('#free')
  await page.click('#ride-switch')
  assert.match(await page.textContent('#ride-name'),/ROADSTER/)
  await page.click('#ride-switch')
  assert.match(await page.textContent('#ride-name'),/SKIMMER/)
  await page.waitForTimeout(900)
  await snap('drive')
  assert.ok(await page.evaluate(()=>window.peak<.0001))
  if(!mobile){
    await page.mouse.click(600,248)
    await page.waitForSelector('#demo')
    assert.match(await page.textContent('h2'),/Billing/)
    await page.keyboard.press('Escape')
    await page.waitForSelector('#panel',{state:'hidden'})
    assert.equal(await page.getAttribute('#scene','data-position'),start)
  }
  assert.deepEqual(errors,[])
  await page.close()
 }
}finally{await browser.close()}
