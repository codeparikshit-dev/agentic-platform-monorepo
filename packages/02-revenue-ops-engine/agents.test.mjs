import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {PGlite} from '@electric-sql/pglite';
import {Workflow} from './engine.mjs';
import {AgentTeam} from './agents.mjs';

test('three agents checkpoint once, restart, and cannot issue a second credit',async()=>{
  const db=new PGlite();
  try{
    await db.exec('CREATE SCHEMA revenue_ops; SET search_path TO revenue_ops;');
    await db.exec(await readFile('schema.sql','utf8'));
    const migration=(await readFile('agents.sql','utf8')).replace(/REVOKE ALL[^;]+;|GRANT SELECT[^;]+;/g,'');
    await db.exec(migration);
    const credits=new Map();let calls=0,modelCalls=0;
    const tool=async(name,args)=>{
      if(name==='billing.preview_credit') return {preview_hash:'approved-digest'};
      if(name==='billing.approve_credit') return {idempotency_key:'key:'+args.approval_id};
      assert.equal(name,'billing.issue_credit');calls++;
      if(!credits.has(args.idempotency_key))credits.set(args.idempotency_key,'cr_501');
      if(calls===1)throw Error('socket reset after commit');
      return {credit_id:credits.get(args.idempotency_key)};
    };
    const workflow=new Workflow(db,tool);
    const id=await workflow.start('tenant_a','inv_9042',2500,'SLA');
    assert.equal((await workflow.tick(id)).state,'awaiting_review');
    const model=async(role)=>{modelCalls++;return JSON.stringify({planner:{path:'standard',rationale:'Within policy'},risk_analyst:{risk:'low',reason:'No flags'},review_writer:{note:'A human must approve the exact digest.'}}[role]);};
    const first=await new AgentTeam(db,model).run(id,'tenant_a');
    assert.equal(first.model_calls,3);assert.equal(first.path,'standard');assert.equal(first.side_effects,0);
    const replay=await new AgentTeam(db,model).run(id,'tenant_a');
    assert.equal(replay.model_calls,0);assert.deepEqual(replay.agents,first.agents);assert.equal(modelCalls,3);
    await assert.rejects(new AgentTeam(db,model).run(id,'tenant_b'),/tenant/);
    assert.equal(calls,0);
    await workflow.review(id,'approved-digest','reviewer',true);
    await workflow.tick(id);
    assert.equal((await workflow.tick(id)).state,'issue');
    await db.query("UPDATE ops_workflow SET due_at=now() WHERE id=$1",[id]);
    assert.equal((await workflow.tick(id)).state,'done');
    assert.equal((await workflow.tick(id)).credit_id,'cr_501');
    assert.equal(credits.size,1);assert.equal(calls,2);
    const rows=await db.query('SELECT count(*)::int AS n FROM ops_agent_step WHERE workflow_id=$1',[id]);
    assert.equal(rows.rows[0].n,3);
    await assert.rejects(new AgentTeam(db,model).run(id,'tenant_a'),/checkpoint/);
  }finally{await db.close();}
});

test('invalid outputs fail closed to manual review',async()=>{
  const db=new PGlite();
  try{
    await db.exec('CREATE SCHEMA revenue_ops; SET search_path TO revenue_ops;');
    await db.exec(await readFile('schema.sql','utf8'));
    await db.exec((await readFile('agents.sql','utf8')).replace(/REVOKE ALL[^;]+;|GRANT SELECT[^;]+;/g,''));
    const workflow=new Workflow(db,async()=>({preview_hash:'digest'}));
    const id=await workflow.start('tenant_a','inv',2501,'test');await workflow.tick(id);
    const result=await new AgentTeam(db,async()=>'{invalid').run(id,'tenant_a');
    assert.equal(result.path,'manual_review');assert.equal(result.model_calls,3);
    assert.equal((await workflow.status(id)).state,'awaiting_review');
  }finally{await db.close();}
});
