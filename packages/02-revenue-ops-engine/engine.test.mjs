import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {setTimeout as sleep} from 'node:timers/promises';
import {PGlite} from '@electric-sql/pglite';
import {Workflow} from './engine.mjs';

test('review gate, worker restart, keyed retry and bounded fallback',async()=>{
  const db=new PGlite();
  try {
    await db.exec(await readFile('schema.sql','utf8'));
    const credits=new Map();
    let drop=true,issues=0;
    const tool=async(name,args)=>{
      if(name==='billing.preview_credit') return {preview_hash:'fixture-digest'};
      if(name==='billing.approve_credit') return {idempotency_key:'idem:'+args.approval_id};
      assert.equal(name,'billing.issue_credit');
      issues++;
      if(!credits.has(args.idempotency_key)) credits.set(args.idempotency_key,'credit-'+credits.size);
      if(drop){drop=false;throw Error('lost reply');}
      return {credit_id:credits.get(args.idempotency_key)};
    };
    let engine=new Workflow(db,tool);
    const create=()=>engine.start('demo','inv_9042',2500,'SLA');
    const id=await create();
    assert.equal((await engine.tick(id)).state,'awaiting_review');
    await assert.rejects(engine.review(id,'changed','lead',true),/mismatch/);
    assert.equal((await engine.tick(id)).state,'awaiting_review');
    assert.equal(issues,0);
    await engine.review(id,'fixture-digest','lead',true);
    assert.equal((await engine.tick(id)).state,'issue');
    assert.equal((await engine.tick(id)).attempt,1);
    engine=new Workflow(db,tool);
    await sleep(1050);
    assert.equal((await engine.tick(id)).credit_id,'credit-0');
    assert.equal(issues,2);
    assert.equal(credits.size,1);
    const timings=[];
    for(let i=0;i<30;i++){
      const start=performance.now(), fresh=await create();
      await engine.tick(fresh);
      await engine.review(fresh,'fixture-digest','lead',true);
      await engine.tick(fresh);
      assert.equal((await engine.tick(fresh)).state,'done');
      timings.push(performance.now()-start);
    }
    const broken=new Workflow(db,async()=>({}));
    const bad=await create();
    for(let i=0;i<3;i++){
      await broken.tick(bad);
      // Advance retry eligibility for this failure-mode test only.
      await db.query('UPDATE ops_workflow SET due_at=now() WHERE id=$1',[bad]);
    }
    assert.equal((await broken.tick(bad)).state,'manual_review');
    timings.sort((a,b)=>a-b);
    await mkdir('artifacts',{recursive:true});
    await writeFile('artifacts/bench-summary.json',JSON.stringify({runtime:process.version,
      backend:'PGlite / in-process tool fixture',serialWorkflows:30,p50Ms:timings[14],p95Ms:timings[28],
      tokenBudget:0,tokensUsed:0,llmUsdPerWorkflow:0,infraUsdPerWorkflow:null},null,2)+'\n');
  } finally {await db.close();}
});
