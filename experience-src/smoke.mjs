import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {tmpdir} from 'node:os'
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'})
try{
for(const width of [1100,390]){
 const p=await browser.newPage({viewport:{width,height:width===390?844:690}})
 p.on('pageerror',e=>console.log(e.message))
 await p.goto(process.env.EXPERIENCE_URL||'http://127.0.0.1:8765/experience/')
 await p.waitForSelector('#scene[data-position]')
 await p.screenshot({path:tmpdir()+'/ride'+width+'.png'})
 await p.click('#tour')
 await p.waitForSelector('dialog[open]',{timeout:60000})
 assert.match(await p.textContent('h2'),/Billing/)
 await p.click('#all')
 assert.equal(await p.locator('.row').count(),6)
 await p.click('[data-i="3"]')
 assert.match(await p.getAttribute('#case-link','href'),/triage/)
 await p.click('#go')
 await p.keyboard.down('d')
 await p.keyboard.down('w')
 await p.waitForFunction(()=>Math.abs(JSON.parse(document.querySelector('#scene').dataset.position).z)>.5)
 await p.keyboard.up('w')
 await p.keyboard.up('d')
 await p.click('#reset')
 await p.waitForSelector('.welcome')
 console.log(width,'passed')
 await p.close()
}
}finally{await browser.close()}
