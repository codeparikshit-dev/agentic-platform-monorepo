import * as THREE from 'three';

const projects = [
  {name:'Billing Action Gateway', kind:'TRANSACTIONAL SAFETY', district:'THE RECEIPT DISTRICT', description:'A credit can succeed even when its receipt disappears. The gateway recovers the original result.', metric:'32 sessions · one provider credit', case:'billing.html', source:'01-mcp-billing-gateway', color:0xf5b781},
  {name:'Multi-Agent Revenue Engine', kind:'HUMAN-GOVERNED AGENTS', district:'THE APPROVAL QUARTER', description:'Three bounded roles draft the path. A human approves the exact action before billing moves.', metric:'3 model calls · 0 on replay', case:'revenue.html', source:'02-revenue-ops-engine', color:0xe8c4a0},
  {name:'LLM Eval & Routing Proxy', kind:'INFERENCE CONTROL', district:'THE MODEL EXCHANGE', description:'Route local inference through measured policy, redaction and schema checks.', metric:'10/10 JSON schema prompts valid', case:'proxy.html', source:'03-llm-eval-proxy', color:0xaac6d7},
  {name:'Voice & Messaging Triage', kind:'HUMAN HANDOFF', district:'THE SIGNAL STATION', description:'Speech enters a private pipeline, resolves a CRM entity and hands off with a local voice reply.', metric:'Audio → CRM → audio ARM demo', case:'triage.html', source:'04-voice-triage-copilot', color:0xd2b6d5},
  {name:'Sandboxed QA Agent', kind:'ISOLATED EXECUTION', district:'THE TEST YARD', description:'A public repository is tested inside a disposable container with network and resource limits.', metric:'Disposable public-repo QA run', case:'qa.html', source:'05-sandbox-qa-agent', color:0xb9d2ba},
  {name:'Spatial Cloud Brain', kind:'DISTRIBUTED STATE', district:'THE MEMORY COMMONS', description:'Multiple clients sync device events and cursors without silently losing a revision.', metric:'40 events · two-client ARM sync', case:'spatial.html', source:'06-spatial-cloud-brain', color:0xd8c9a2},
];

import {createWorld} from './world.js';
const $=id=>document.getElementById(id);
let nearby=-1,world;
const dialog=$('project-dialog');
function openProject(){if(nearby<0)return;const p=projects[nearby];$('project-title').textContent=p.name;$('description').textContent=p.description;$('metric').textContent=p.metric;$('case-link').href='../'+p.case;$('code-link').href='https://github.com/codeparikshit-dev/agentic-platform-monorepo/tree/main/packages/'+p.source;world.pause(true);dialog.showModal();}
$('interact').onclick=openProject;
document.addEventListener('keydown',e=>{if(e.key.toLowerCase()==='e'&&!dialog.open)openProject();});
$('close').onclick=()=>dialog.close();dialog.addEventListener('close',()=>world.pause(false));
$('reset').onclick=()=>world.reset();
try{world=createWorld($('scene'),i=>{nearby=i;$('interact').hidden=i<0;if(i>=0)$('interact').textContent='E / Explore '+projects[i].name;});}catch(e){$('help').textContent='3D could not start. Open the standard portfolio using the link above.';console.error(e);}
