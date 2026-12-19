import assert from 'node:assert/strict';
import { randomUUID, createHash } from 'node:crypto';
import { mkdtemp, readFile, mkdir, writeFile } from 'node:fs/promises';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import EmbeddedPostgres from './native-cluster.mjs';
import pg from 'pg';

const listen = server => new Promise((resolve, reject) =>
  server.once('error', reject).listen(0, '127.0.0.1', () => resolve(server.address().port)));
const close = server => new Promise(resolve => server.close(resolve));
const probe = net.createServer();
const port = await listen(probe);
await close(probe);
const password = randomUUID();
const db = new EmbeddedPostgres({
  databaseDir: await mkdtemp(path.join(os.tmpdir(),'billing-bench-')), port, password,
  persistent:false, authMethod:'scram-sha-256', onLog:()=>{}, onError:()=>{},
  postgresFlags:['-c','listen_addresses=127.0.0.1','-c','statement_timeout=10000']
});
const pool = new pg.Pool({host:'127.0.0.1',port,user:'postgres',password,database:'postgres',max:40});
const scalar = async (sql,args=[],client=pool) => Object.values((await client.query(sql,args)).rows[0])[0];
const drop = new Set(), trace = [];
let posts=0, lookups=0;
function record(line) { console.log(line); trace.push(line); }
const provider = http.createServer(async (req,res) => {
  try {
    const key=req.headers['idempotency-key'];
    let receipt;
    if(req.method==='POST' && req.url==='/credits') {
      posts++;
      let body='';
      for await(const chunk of req) body+=chunk;
      receipt=await scalar(`INSERT INTO sandbox VALUES($1,$2,DEFAULT)
        ON CONFLICT(k) DO UPDATE SET k=excluded.k WHERE sandbox.payload=excluded.payload
        RETURNING jsonb_build_object('id','cr_'||id,'payload',payload,'key',k)`,[key,body]);
      if(drop.delete(key)) { res.socket.destroy(); return; }
    } else if(req.method==='GET' && req.url==='/credits') {
      lookups++;
      receipt=await scalar("SELECT jsonb_build_object('id','cr_'||id,'payload',payload,'key',k) FROM sandbox WHERE k=$1",[key]);
    } else { res.writeHead(404).end(); return; }
    res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store'}).end(JSON.stringify(receipt));
  } catch(error) { res.writeHead(500).end(String(error)); }
});
let origin;
async function approval(){
  const t=randomUUID(), a=randomUUID();
  const hash=cents=>scalar("SELECT billing.payload_hash($1,'inv_9042','USD',$2,'SLA')",[t,cents]);
  const h=await hash(2500);
  const k=await scalar("SELECT billing.approve($1,$2,'inv_9042','USD',2500,'SLA',$3,'lead')",[t,a,h]);
  return {t,a,k,h,hash};
}
const claim=(p,client=pool)=>scalar('SELECT billing.claim($1,$2,$3,$4)',[p.t,p.a,p.k,p.h],client);
const finish=(p,c,status,id=null)=>pool.query('SELECT billing.finish($1,$2,$3,$4,$5)',[p.t,p.a,c.attempt,status,id]);
async function dispatch(p,c){
  assert.ok(['POST','LOOKUP'].includes(c.action));
  const payload={tenant:p.t,invoice:c.invoice,currency:c.currency,cents:c.amount_cents,reason:c.reason};
  const response=await fetch(origin+'/credits',{
    method:c.action==='POST'?'POST':'GET', headers:{'Idempotency-Key':c.key},
    body:c.action==='POST'?JSON.stringify(payload):undefined,signal:AbortSignal.timeout(5000)
  });
  assert.equal(response.status,200);
  const receipt=await response.json();
  assert.equal(receipt.key,p.k);
  assert.deepEqual(receipt.payload,payload);
  await finish(p,c,'POSTED',receipt.id);
  return receipt.id;
}
async function dueClaim(p){
  let c=await claim(p);
  while(c.action==='WAIT'){
    await sleep(Math.max(5,Date.parse(c.until)-Date.now()+2));
    c=await claim(p);
  }
  return c;
}
async function reset(p,c){
  drop.add(p.k);
  await assert.rejects(dispatch(p,c),e=>['UND_ERR_SOCKET','ECONNRESET'].includes(e.cause?.code));
}
async function storm(){
  const p=await approval(), changed={...p,h:await p.hash(2501)};
  const clients=await Promise.all(Array.from({length:32},()=>pool.connect()));
  const holder=await pool.connect();
  let claims,lockSamples;
  try {
    await holder.query('BEGIN');
    await holder.query('SELECT FROM billing.approvals WHERE approval_id=$1 FOR UPDATE',[p.a]);
    const pending=Promise.all(clients.map((client,i)=>i<25?claim(p,client):
      assert.rejects(claim(changed,client),{code:'22023'})));
    const start=performance.now();
    let blocked=0;
    while(blocked<32 && performance.now()-start<5000){
      blocked=Number(await scalar("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type='Lock' AND query LIKE 'SELECT billing.claim%'"));
    }

    await sleep(50);
    const waits=await pool.query(`SELECT extract(epoch FROM clock_timestamp()-l.waitstart)*1000 AS ms
      FROM pg_locks l JOIN pg_stat_activity s USING(pid)
      WHERE NOT l.granted AND s.query LIKE 'SELECT billing.claim%'`);
    lockSamples=waits.rows.map(row=>Number(row.ms));
    await holder.query('COMMIT');
    claims=await pending;
    assert.equal(lockSamples.length,32);
    assert.equal(blocked,32);
  } finally {
    await holder.query('ROLLBACK'); holder.release();
    clients.forEach(c=>c.release());
  }
  assert.equal(claims.filter(c=>c?.action==='WAIT').length,24);
  const winners=claims.filter(c=>c?.action==='POST');
  assert.equal(winners.length,1);
  record('32 concurrent sessions | 25 valid claims, 1 POST claim, 24 WAIT');
  record('7 altered previews | 2500 -> 2501 cents | all rejected with SQLSTATE 22023');
  await reset(p,winners[0]);
  record('POST /credits | provider committed cr_501 | TCP connection reset');
  // Simulate worker loss by withholding finish; allow the real lease to expire.
  const next=await dueClaim(p);
  assert.equal(next.action,'LOOKUP');
  await assert.rejects(finish(p,winners[0],'POSTED','cr_501'),/stale attempt/);
  record('30-second lease expired | attempt 2 claimed LOOKUP | stale attempt 1 fenced');
  assert.equal(await dispatch(p,next),'cr_501');
  assert.deepEqual(await claim(p),{action:'REPLAY',credit_id:'cr_501'});
  for(const table of ['billing.approvals','sandbox','billing.ledger'])
    assert.equal(Number(await scalar('SELECT count(*) FROM '+table)),1);
  assert.equal(posts,1);assert.equal(lookups,1);
  record('GET /credits -> cr_501 | replay cr_501 | 1 approval, 1 provider credit, 1 ledger row');
  return {sessions:32,valid:25,altered:7,providerPosts:posts,providerLookups:lookups,dbLockWaitLowerBoundMs:quantiles(lockSamples)};
}
function quantiles(values){
  const sorted=values.toSorted((a,b)=>a-b);
  return Object.fromEntries([50,95,99].map(q=>['p'+q,sorted[Math.ceil(sorted.length*q/100)-1]]));
}
let started=false;
try {
  await db.initialise(); await db.start(); started=true;
  const schema=await readFile('schema.sql','utf8');
  await pool.query(schema);
  await pool.query('CREATE TABLE sandbox(k text PRIMARY KEY,payload jsonb NOT NULL,id bigint GENERATED ALWAYS AS IDENTITY (START WITH 501))');
  origin='http://127.0.0.1:'+await listen(provider);
  const contention=await storm();
  const elapsed=[], recovery=[];
  const start=performance.now(), initialPosts=posts;
  for(let i=0;i<100;i++){
    const begin=performance.now(), p=await approval(), c=await claim(p);
    if(i%5===0){
      await reset(p,c); await finish(p,c,'UNCERTAIN');
      const retry=performance.now();
      const id=await dispatch(p,await dueClaim(p));
      assert.equal((await claim(p)).credit_id,id);
      recovery.push(performance.now()-retry);
    } else await dispatch(p,c);
    elapsed.push(performance.now()-begin);
  }
  const seconds=(performance.now()-start)/1000;
  assert.equal(posts-initialPosts,100);
  assert.equal(Number(await scalar('SELECT count(*) FROM billing.ledger')),101);
  assert.equal(Number(await scalar('SELECT count(*) FROM sandbox')),101);
  const rate=process.env.INFRA_USD_PER_HOUR===undefined?null:Number(process.env.INFRA_USD_PER_HOUR);
  assert.ok(rate===null || (Number.isFinite(rate)&&rate>=0));
  const summary={date:new Date().toISOString(),postgres:await scalar('SHOW server_version'),node:process.version,
    platform:os.platform(),cpu:os.cpus()[0]?.model,schemaSha256:createHash('sha256').update(schema).digest('hex'),
    workflows:100,benchmarkConcurrency:1,faults:20,duplicateCredits:0,contention,
    workflowMs:quantiles(elapsed),recoveryIncludingBackoffMs:quantiles(recovery),wallSeconds:seconds,
    inputTokens:0,outputTokens:0,llmUsdPerWorkflow:0,infraUsdPerHour:rate,infraUsdPerWorkflow:rate===null?null:rate*seconds/360000};
  await mkdir('artifacts',{recursive:true});
  await writeFile('artifacts/bench-summary.json',JSON.stringify(summary,null,2)+'\n');
  await writeFile('artifacts/trace.json',JSON.stringify(trace,null,2)+'\n');
  console.log(summary);
} finally {
  if(provider.listening) await close(provider);
  await pool.end();
  if(started) await db.stop();
}


