import './exhibits.css'
import {exhibits, exhibit} from './exhibits.js'
import {soundscape} from './sound.js'
const audio=soundscape()

const projects = [
  {name:'Billing Action Gateway', kind:'TRANSACTIONAL SAFETY', district:'THE RECEIPT DISTRICT', description:'A credit can succeed even when its receipt disappears. The gateway recovers the original result.', metric:'100 billing trials · 0 duplicate credits', case:'billing.html', source:'01-mcp-billing-gateway', color:0xf5b781},
  {name:'Multi-Agent Revenue Engine', kind:'HUMAN-GOVERNED AGENTS', district:'THE APPROVAL QUARTER', description:'Three bounded roles draft the path. A human approves the exact action before billing moves.', metric:'3 model calls · 0 on replay', case:'revenue.html', source:'02-revenue-ops-engine', color:0xe8c4a0},
  {name:'LLM Eval & Routing Proxy', kind:'INFERENCE CONTROL', district:'THE MODEL EXCHANGE', description:'Route local inference through measured policy, redaction and schema checks.', metric:'Local fallback · 271.66 ms in one test', case:'proxy.html', source:'03-llm-eval-proxy', color:0xaac6d7},
  {name:'Voice & Messaging Triage', kind:'HUMAN HANDOFF', district:'THE SIGNAL STATION', description:'Speech enters a private pipeline, resolves a CRM entity and hands off with a local voice reply.', metric:'Synthetic voice → CRM → human review', case:'triage.html', source:'04-voice-triage-copilot', color:0xd2b6d5},
  {name:'Sandboxed QA Agent', kind:'ISOLATED EXECUTION', district:'THE TEST YARD', description:'A public repository is tested inside a disposable container with network and resource limits.', metric:'1 test passed · network disabled', case:'qa.html', source:'05-sandbox-qa-agent', color:0xb9d2ba},
  {name:'Spatial Cloud Brain', kind:'DISTRIBUTED STATE', district:'THE MEMORY COMMONS', description:'Multiple clients sync device events and cursors without silently losing a revision.', metric:'40 events · two-client ARM sync', case:'spatial.html', source:'06-spatial-cloud-brain', color:0xd8c9a2},
];

import {createWorld} from './world.js';
const $=id=>document.getElementById(id), panel=$('panel'), content=$('content')
let world,near=-1
function display(html,i=-1){
 panel.classList.toggle('showcase',i>=0 && !!world)
 world?.exhibit(i)
 panel.scrollTop=0
 content.innerHTML=html
 world?.pause(true)
 if(!panel.open)panel.showModal()
}
function project(i){
 const p=projects[i]
 world?.discover(i)
 panel.style.setProperty('--accent',exhibits[i].color)
 display(`<button id="all">← All projects</button>
   <small>0${i+1}　/　${p.district}</small>
   <h2 id="panel-title">${p.name}</h2>
   <section id="demo"></section>
   <section id="evidence"></section>`,i)
 exhibit(i,p,audio,world)
 audio.cue('open',i)
 $('all').onclick=index
 if(world && near!==i){
   const button=document.createElement('button')
   button.className='primary'
   button.id='pin'
   button.textContent='Show directions on map'
   button.onclick=()=>{audio.cue('pin');panel.close();world.pin(i,p.name)}
   content.append(button)
 }
}
function index(){
 audio.cue("open")
 display('<small>PARIKSHIT BANJARE</small><h2 id="panel-title">Selected work</h2>'+(world?'<canvas id="atlas" width="180" height="140" aria-label="Choose a numbered destination"></canvas>':'')+projects.map((p,i)=>'<button class="row" data-i="'+i+'">0'+(i+1)+'　'+p.name+'<span>→</span></button>').join('')+'<nav><a href="../advanced.html">14 labs ↗</a><a href="https://parikshit-omni.duckdns.org/products/">Product studio ↗</a><a href="../">Full portfolio ↗</a></nav>')
 content.querySelectorAll('.row').forEach(b=>b.onclick=()=>project(+b.dataset.i))
 if(world){
 const c=$('atlas')
 c.style.width='min(100%,232px)'
 c.style.height='auto'
 c.getContext('2d').drawImage($('map'),0,0)
 c.onclick=e=>{const r=c.getBoundingClientRect();world.pick((e.clientX-r.left)*180/r.width,(e.clientY-r.top)*140/r.height,project)}
 }
}
$('work').onclick=$('expand').onclick=index
$('close').onclick=()=>panel.close()
panel.onclose=()=>{
 world?.exhibit(-1)
 world?.pause(false)
 audio.cue('close')
}
$('interact').onclick=()=>project(near)
document.addEventListener('keydown',e=>{if(!panel.open&&near>=0&&e.key.toLowerCase()==='e')project(near)})
try{
 world=createWorld($('scene'),i=>{
 near=i
 $('interact').hidden=i<0
 if(i>=0)$('interact').textContent='Try '+exhibits[i].title+' ↗'
 },project,audio)
 $('tilt').onclick=()=>{world.drive();world.enableTilt()}
 $('free').onclick=()=>world.drive()
 $('reset').onclick=()=>world.reset()
}catch(e){console.error(e);$('tilt').onclick=$('free').onclick=index;$('help').textContent='3D unavailable · Browse projects above'}
