import {randomUUID,createHmac} from 'node:crypto';

export class Workflow {
  constructor(db, callTool) {
    this.db=db;
    this.callTool=callTool;
  }
  async start(tenant,invoice,cents,reason) {
    const id=randomUUID();
    await this.db.query('INSERT INTO ops_workflow(id,tenant,invoice,cents,reason) VALUES($1,$2,$3,$4,$5)',
      [id,tenant,invoice,cents,reason]);
    return id;
  }
  async status(id) {
    const {rows}=await this.db.query('SELECT * FROM ops_workflow WHERE id=$1',[id]);
    if (!rows.length) throw Error('Unknown workflow');
    return rows[0];
  }
  async review(id,digest,reviewer,accept) {
    if (!reviewer?.trim() || typeof accept!=='boolean') throw Error('Reviewer and decision required');
    const {rows}=await this.db.query(`UPDATE ops_workflow SET state=$4,reviewer=$3
      WHERE id=$1 AND digest=$2 AND state='awaiting_review' RETURNING id`,
      [id,digest,reviewer,accept?'bind':'rejected']);
    if (!rows.length) throw Error('Stale review or digest mismatch');
  }
  async tick(id, approvalToken, authorization) {
    // Reserve an attempt before network I/O. Generation fences late completions.
    const {rows}=await this.db.query(`UPDATE ops_workflow SET attempt=attempt+1,generation=generation+1,
      due_at=now()+interval '30 seconds' WHERE id=$1 AND due_at<=now() AND attempt<3
      AND state IN ('preview','bind','issue') RETURNING *`,[id]);
    if (!rows.length) {
      await this.db.query(`UPDATE ops_workflow SET state='manual_review',generation=generation+1
        WHERE id=$1 AND attempt=3 AND due_at<=now() AND state IN ('preview','bind','issue')`,[id]);
      return this.status(id);
    }
    const w=rows[0];
    const args={tenant_id:w.tenant,invoice_id:w.invoice,amount_cents:w.cents,reason:w.reason};
    const steps={
      preview:['billing.preview_credit',args,'preview_hash','awaiting_review'],
      bind:['billing.approve_credit',{...args,preview_hash:w.digest,approved_by:w.reviewer,approval_id:id},'idempotency_key','issue'],
      issue:['billing.issue_credit',{tenant_id:w.tenant,approval_id:id,idempotency_key:w.idem_key,amount_cents:w.cents},'credit_id','done']
    };
    const [name,input,field,next]=steps[w.state];
    let value;
    try {
      const output=await this.callTool(name,input,w.state==='bind'?approvalToken:undefined,authorization);
      value=output?.[field];
      if (typeof value!=='string' || !value.trim()) throw Error('Missing tool output');
    } catch {
      await this.db.query(`UPDATE ops_workflow SET state=CASE WHEN attempt=3 THEN 'manual_review' ELSE state END,
        due_at=now()+attempt*interval '1 second' WHERE id=$1 AND generation=$2`,[id,w.generation]);
      return this.status(id);
    }
    const column={preview:'digest',bind:'idem_key',issue:'credit_id'}[w.state];
    await this.db.query(`UPDATE ops_workflow SET ${column}=$3,state=$4,attempt=0,due_at=now()
      WHERE id=$1 AND generation=$2 AND state=$5`,[id,w.generation,value,next,w.state]);
    return this.status(id);
  }
}

async function serviceToken(tenant,authorization) {
  if(process.env.VERIFY_URL){
    const r=await fetch(process.env.VERIFY_URL,{method:'POST',redirect:'error',
      headers:{authorization,'x-delegation-key':process.env.DELEGATION_KEY,'content-type':'application/json'},
      body:JSON.stringify({exchange:'revenue'}),signal:AbortSignal.timeout(4000)});
    if(!r.ok) throw Error('Delegation denied');
    return (await r.json()).access_token;
  }
  const secret=process.env.GATEWAY_JWT_SECRET;
  if (!secret || secret.length<32) throw Error('Missing signing key');
  const encode=value=>Buffer.from(JSON.stringify(value)).toString('base64url');
  const data=encode({alg:'HS256',typ:'JWT'})+'.'+encode({sub:'revenue-service',tenant_id:tenant,
    roles:['billing:read','billing:issue'],iss:'agentic-platform-local',aud:'mcp-billing-gateway',
    exp:Math.floor(Date.now()/1000)+300});
  return data+'.'+createHmac('sha256',secret).update(data).digest('base64url');
}

export function gateway(url) {
  return async(name,args,approvalToken,authorization)=>{
    const id=randomUUID();
    const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+(approvalToken??await serviceToken(args.tenant_id,authorization))},
      signal:AbortSignal.timeout(5000),body:JSON.stringify({jsonrpc:'2.0',id,method:'tools/call',
        params:{name,arguments:args}})});
    if (!response.ok) throw Error('Gateway HTTP '+response.status);
    const message=await response.json();
    if (message.id!==id || message.error) throw Error('Gateway rejected request');
    return message.result?.content?.[0]?.json;
  };
}
