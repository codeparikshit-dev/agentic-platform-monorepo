// Local scenarios with a fresh state per visit. No requests reach action APIs.
export const exhibits = [
  {
    color:'#ffca76', title:'Billing gateway', proof:'billing.json', media:'walkthrough.mp4',
    question:'A $25 credit is approved. What if the receipt goes missing?',
    labels:['Request','Provider','Ledger'],
    start:()=>['$25.00','0 credits','Waiting'],
    action:'Drop the response',
    run(s) {
      if (!s.receipt) {
        s.receipt='cr_501'
        return ['fault','The provider issued the credit, but the connection dropped before the receipt arrived.','Retry safely',['Timeout','1 credit','Unknown']]
      }
      return ['success','The same approval key retrieves the original receipt. No second credit was issued.',null,['Recovered','1 credit',s.receipt]]
    }
  },
  {
    color:'#82ead3', title:'Revenue agents', proof:'agents-arm-smoke.json',
    question:'What happens when three agents finish a review?',
    labels:['Planner','Risk analyst','Reviewer'],
    start:()=>['Ready','Waiting','Waiting'],
    action:'Run the team',
    run(s) {
      if (!s.saved) {
        s.saved=['Standard','Low risk','Draft ready']
        return ['step','All three outputs are saved. Billing still needs a human decision.','Replay review',s.saved]
      }
      return ['success','Replay uses the saved outputs. Zero new model calls and no billing action.',null,s.saved]
    }
  },
  {
    color:'#b6c3ff', title:'Model routing', proof:'local-fallback.json',
    question:'Can a request survive a model outage?',
    labels:['Input','Primary','Fallback'],
    start:()=>['A@demo.test','Online','Idle'],
    action:'Redact email',
    run(s) {
      if (!s.input) {
        s.input='A@demo.test'.replace(/\S+@\S+/g,'[EMAIL]')
        return ['step','The email is removed before routing. Now take the primary model offline.','Fail primary model',[s.input,'Online','Idle']]
      }
      return ['success','The fallback receives only the redacted input and returns a response.',null,[s.input,'Offline','Answered']]
    }
  },
  {
    color:'#ff9e93', title:'Voice triage', proof:'voice-demo.json', media:'voice-demo.mp4',
    question:'Who handles a caller asking for a refund?',
    labels:['Speech','CRM','Handoff'],
    start:()=>['Incoming','Waiting','Waiting'],
    action:'Resolve caller',
    run(s) {
      if (!s.intent) {
        s.intent='Refund'
        return ['step','“I need a refund for an invoice.” The caller matches a CRM record. Who should respond?','Request review',[s.intent,'Matched','Pending']]
      }
      return ['success','A human receives the refund request. The voice reply acknowledges the request without promising a refund.',null,[s.intent,'Matched','Queued']]
    }
  },
  {
    color:'#c1e78b', title:'Sandboxed QA', proof:'qa-public-run.json',
    question:'Can a test contact an outside server?',
    labels:['Runner','Network','Report'],
    start:()=>['Queued','Isolated','Waiting'],
    action:'Try an outbound call',
    run(s) {
      if (!s.denied) {
        s.denied=true
        return ['fault','The disposable runner has no network access. The test fails inside the sandbox.','Collect evidence',['Failed','Blocked','Pending']]
      }
      return ['success','The failure is recorded and the sandbox is discarded. This example runs no external code.',null,['Removed','Blocked','1 failure']]
    }
  },
  {
    color:'#f2b9ff', title:'Spatial sync', proof:'spatial-client-sync.json',
    question:'What if both devices resend their events?',
    labels:['Phone','Headset','Unique events'],
    start:()=>['Offline','Offline','0'],
    action:'Sync both devices',
    run(s) {
      const replay=!!s.ids
      s.ids ??= new Set()
      for(const device of ['Phone','Headset']) s.ids.add(device+'-01')
      return [replay?'success':'step',replay?'Both retries have already been seen. Neither adds an event.':'Each device has its own event ID. Now replay both uploads.',replay?null:'Replay uploads',['Sent 01','Sent 01',s.ids.size]]
    }
  }
]


// Alternate branches are illustrative. Recorded runs are linked separately.
const alternatives = [
  ['Change to $26', 'fault', 'The new amount no longer matches the approval. The retry is rejected and the original credit stays intact.', ['Rejected','1 credit','Unchanged']],
  ['Skip approval', 'fault', 'The agent cannot approve its own draft. Billing stays blocked until a reviewer signs off.', ['Standard','Low risk','Blocked']],
  ['Keep primary online', 'success', 'The primary model answers the redacted request. The backup stays idle.', ['[EMAIL]','Answered','Idle']],
  ['Auto-refund', 'fault', 'Recognizing the caller does not authorize a refund. The request still needs review.', ['Refund','Matched','Blocked']],
  ['Keep testing', 'success', 'An offline test can still run. The network restriction stays in place and the failed call is logged.', ['Running','Blocked','1 failure']],
  ['Send new event', 'success', 'The phone sends a different event ID. The shared history grows by one.', ['Sent 02','Sent 01','3']]
]

export function exhibit(i, project, audio, world) {
  const spec=exhibits[i]
  const root=document.getElementById('demo')
  root.innerHTML=`<div class="demo-top"><small>Interactive simulation</small><button id="again">↺ Reset</button></div>
    <div class="trace">${spec.labels.map(label=>`<div><span>${label}</span><b></b></div>`).join('')}</div>
    <p role="status" id="outcome"></p><div class="choices"><button id="run" class="primary"></button><button id="alt" hidden></button></div>`
  const run=root.querySelector('#run')
  const again=root.querySelector('#again')
  const status=root.querySelector('#outcome')
  const alt=root.querySelector('#alt')
  const [choice,branch,explanation,result]=alternatives[i]
  alt.textContent=choice
  let state, finished
  function paint(kind,text,action,values){
    finished=!action
    alt.hidden=finished || kind==='start'
    root.dataset.stage=kind
    root.querySelectorAll('.trace b').forEach((el,j)=>el.textContent=values[j])
    status.textContent=text
    run.textContent=action||'Try again'
    world?.stage(kind)
  }
  function reset(){
    state={}
    paint('start',spec.question,spec.action,spec.start())
  }
  again.onclick=()=>{reset();audio.cue('close')}
  alt.onclick=()=>{
    paint(branch,explanation,null,result)
    audio.cue(branch,i)
    run.focus({preventScroll:true})
  }
  run.onclick=()=>{
    if(finished)return again.click()
    const result=spec.run(state)
    paint(...result)
    audio.cue(result[0],i)
  }
  reset()
  const evidence=document.getElementById('evidence')
  evidence.innerHTML=`<small>Recorded test</small><strong>${project.metric}</strong>
    <nav><a id="case-link" href="../${project.case}">Case study ↗</a>
    <a href="../${spec.proof}">Test data ↗</a>
    <a href="https://github.com/codeparikshit-dev/agentic-platform-monorepo/tree/main/packages/${project.source}">Source ↗</a>
    ${spec.media?`<a href="../${spec.media}">Watch demo ↗</a>`:''}</nav>`
}
