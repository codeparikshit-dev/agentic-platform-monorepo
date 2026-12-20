import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {tmpdir} from 'node:os'
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'})
try{
for(const width of [1100,390]){
 const p=await browser.newPage({hasTouch:width===390,isMobile:width===390,viewport:{width,height:width===390?844:690}})
 p.on('pageerror',e=>console.log(e.message))
 await p.goto(process.env.EXPERIENCE_URL||'http://127.0.0.1:8765/experience/')
 await p.waitForSelector('#scene[data-position]')
 await p.screenshot({path:tmpdir()+'/ride'+width+'.png'})
 const position=()=>p.getAttribute('#scene','data-position')
 const start=await position()
 await p.click('#work')
 await p.click('[data-i="3"]')
 assert.match(await p.getAttribute('#case-link','href'),/triage/)
 assert.equal(await p.locator('#go,#tour').count(),0)
 await p.click('#close')
 if(width===390){
   await p.evaluate(()=>{DeviceOrientationEvent.requestPermission=async()=>'granted'})
   await p.tap('#tilt')
   const sample=gamma=>p.evaluate(gamma=>window.dispatchEvent(new DeviceOrientationEvent('deviceorientation',{gamma,beta:0})),gamma)
   await sample(0)
   await sample(25)
   await p.waitForSelector('#gyro[aria-pressed=true]')
   assert.equal(await position(),start)
   const session=await p.context().newCDPSession(p)
   const r=await p.locator('[data-k=w]').boundingBox()
   await session.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:r.x+20,y:r.y+20}]})
   await p.waitForFunction(()=>JSON.parse(document.querySelector('#scene').dataset.position).z>.2)
   await session.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})
   await p.tap('#gyro')
   await p.evaluate(()=>{DeviceOrientationEvent.requestPermission=async()=>'denied'})
   await p.tap('#gyro')
   await p.getByText(/Tilt unavailable/).waitFor()
   assert.ok(await p.locator('[data-k=a]').isVisible())
 }else{
   assert.ok(!await p.isVisible('#tilt'))
   await p.click('#free')
   assert.equal(await position(),start)
   await p.keyboard.down('ArrowRight')
   await p.keyboard.down('w')
   await p.waitForFunction(()=>JSON.parse(document.querySelector('#scene').dataset.position).z>.5)
   await p.keyboard.up('w')
   await p.keyboard.up('ArrowRight')
 }
 await p.click('#reset')
 await p.waitForSelector('.welcome')
 console.log(width,'passed')
 await p.close()
}
}finally{await browser.close()}
