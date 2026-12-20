// Three bounded roles. Only the existing Workflow can issue billing mutations.
export const ROLES=['planner','risk_analyst','review_writer'];
export const MAX_CALLS=3, MAX_OUTPUT_TOKENS=192;
const prompts={
  planner:w=>`You are a planning agent. For invoice ${w.invoice}, ${w.cents} cents and reason ${w.reason}, return JSON {"path":"standard"|"manual_review","rationale":"..."}. You cannot authorize a credit.`,
  risk_analyst:w=>`You are a risk analyst. Inspect only this invoice metadata: ${w.invoice}, ${w.cents} cents, reason ${w.reason}. Return JSON {"risk":"low"|"high","reason":"..."}. Do not request tools or personal data.`,
  review_writer:w=>`You are a reviewer-note writer. Summarize invoice ${w.invoice}, ${w.cents} cents, reason ${w.reason}. Return JSON {"note":"..."}. Say a human must approve the exact digest before any credit.`
};
const valid={planner:o=>(o.path==='standard'||o.path==='manual_review')&&typeof o.rationale==='string',risk_analyst:o=>(o.risk==='low'||o.risk==='high')&&typeof o.reason==='string',review_writer:o=>typeof o.note==='string'&&o.note.includes('human')};
function safe(value){return String(value??'').slice(0,500).replace(/[\r\n]/g,' ');}
export class AgentTeam {
  constructor(db,model){this.db=db;this.model=model;}
  async run(workflowId,tenant,authorization){
    const {rows}=await this.db.query('SELECT * FROM ops_workflow WHERE id=$1 AND tenant=$2',[workflowId,tenant]);
    if(!rows.length) throw Error('Unknown workflow or tenant');
    const w=rows[0];
    if(w.state!=='awaiting_review') throw Error('Human review checkpoint required');
    const outputs={}; let calls=0;
    for(const role of ROLES){
      // Unique constraint ensures one durable output per role and workflow.
      const prior=await this.db.query('SELECT output FROM ops_agent_step WHERE workflow_id=$1 AND role=$2',[workflowId,role]);
      if(prior.rows.length){outputs[role]=prior.rows[0].output;continue;}
      if(calls>=MAX_CALLS) throw Error('Agent budget exhausted');
      calls++;
      let output;
      try{
        const response=await this.model(role,prompts[role]({...w,invoice:safe(w.invoice),reason:safe(w.reason)}),64,authorization);
        output=typeof response==='string'?JSON.parse(response):response;
        if(!output || !valid[role](output) || JSON.stringify(output).length>800) throw Error('Invalid agent output');
      }catch{output=role==='planner'?{path:'manual_review',rationale:'Model unavailable or invalid'}:role==='risk_analyst'?{risk:'high',reason:'Model unavailable or invalid'}:{note:'A human must approve the exact digest; automated drafting was unavailable.'};}
      const saved=await this.db.query(`INSERT INTO ops_agent_step(workflow_id,tenant,role,output)
        SELECT id,tenant,$3,$4::jsonb FROM ops_workflow WHERE id=$1 AND tenant=$2 AND state='awaiting_review'
        ON CONFLICT(workflow_id,role) DO NOTHING RETURNING output`,[workflowId,tenant,role,JSON.stringify(output)]);
      if(!saved.rows.length){
        const replay=await this.db.query('SELECT output FROM ops_agent_step WHERE workflow_id=$1 AND role=$2',[workflowId,role]);
        if(!replay.rows.length) throw Error('Review state changed');
        outputs[role]=replay.rows[0].output;
      }else outputs[role]=saved.rows[0].output;
    }
    const path=outputs.planner.path==='standard'&&outputs.risk_analyst.risk==='low'?'standard':'manual_review';
    await this.db.query(`UPDATE ops_workflow SET draft_path=$3,draft_text=$4 WHERE id=$1 AND tenant=$2 AND state='awaiting_review'`,
      [workflowId,tenant,path,outputs.review_writer.note]);
    return {workflow_id:workflowId,path,agents:outputs,model_calls:calls,token_cap:MAX_OUTPUT_TOKENS,approval_required:true,side_effects:0};
  }
}
