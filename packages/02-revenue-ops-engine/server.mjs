import http from 'node:http';
import pg from 'pg';
import {createHmac,timingSafeEqual} from 'node:crypto';
import {Workflow,gateway} from './engine.mjs';
import {AgentTeam} from './agents.mjs';
const db=new pg.Pool({connectionString:process.env.DATABASE_URL,options:'-c search_path=revenue_ops'});
const engine=new Workflow(db,gateway(process.env.GATEWAY_URL));
const team=new AgentTeam(db,async(role,prompt,max_tokens,authorization)=>{
  const response=await fetch(process.env.PROXY_URL+'/v1/chat/completions',{
    method:'POST',headers:{'content-type':'application/json',authorization},redirect:'error',
    signal:AbortSignal.timeout(30000),body:JSON.stringify({model:'local',max_tokens,
      response_format:{type:'json_object'},messages:[{role:'user',content:prompt}]})});
  if(!response.ok) throw Error('Model unavailable');
  const data=await response.json();
  return data.choices?.[0]?.message?.content;
});
async function principal(req, role) {
  const secret=process.env.GATEWAY_JWT_SECRET??'';
  if(!process.env.VERIFY_URL && secret.length<32) throw Error('Auth not configured');
  const token=(req.headers.authorization??'').match(/^Bearer ([A-Za-z0-9_.-]+)$/i)?.[1];
  if(!token) return {status:401};
  try {
    if(process.env.VERIFY_URL){
      const response=await fetch(process.env.VERIFY_URL,{method:'POST',redirect:'error',
        headers:{authorization:req.headers.authorization,'content-type':'application/json'},
        body:'{}',signal:AbortSignal.timeout(4000)});
      if(!response.ok) return {status:401};
      const claims=await response.json();
      return claims.roles.includes(role)?claims:{status:403};
    }
    const [header,payload,signature,...extra]=token.split('.');
    if(extra.length) throw Error();
    const h=JSON.parse(Buffer.from(header,'base64url'));
    if(h.alg!=='HS256') throw Error();
    const expected=createHmac('sha256',secret).update(header+'.'+payload).digest();
    const actual=Buffer.from(signature,'base64url');
    if(actual.length!==expected.length || !timingSafeEqual(actual,expected)) throw Error();
    const c=JSON.parse(Buffer.from(payload,'base64url'));
    if(c.iss!=='agentic-platform-local' || c.aud!=='mcp-billing-gateway' ||
      !Number.isFinite(c.exp) || c.exp<=Date.now()/1000 || (c.nbf && c.nbf>Date.now()/1000) ||
      typeof c.sub!=='string' || !c.sub || typeof c.tenant_id!=='string' || !Array.isArray(c.roles)) throw Error();
    return c.roles.includes(role)?c:{status:403};
  } catch {return {status:401};}
}
const buckets=new Map();
function limited(c,path){
  const key=JSON.stringify([c.tenant_id,c.sub,path]), now=Date.now();
  const old=buckets.get(key)??[60,now];
  const tokens=Math.min(60,old[0]+(now-old[1])/1000);
  buckets.delete(key);
  buckets.set(key,[tokens>=1?tokens-1:tokens,now]);
  if(buckets.size>10000) buckets.delete(buckets.keys().next().value);
  return tokens<1;
}
http.createServer(async(req,res)=>{
  try{
    let result;
    if(req.method==='GET' && req.url==='/health') result={ok:(await db.query('select 1')).rowCount===1};
    else if(req.method==='POST'){
      const c=await principal(req,req.url==='/review'?'billing:approve':'revenue:operate');
      if(c.status){res.writeHead(c.status).end();return;}
      if(limited(c,req.url)){res.writeHead(429,{'Retry-After':'1'}).end();return;}
      let raw='';
      for await(const part of req){raw+=part;if(raw.length>8192)throw Error('Body too large');}
      const p=JSON.parse(raw);
      if(p.tenant && p.tenant!==c.tenant_id){res.writeHead(403).end();return;}
      if(req.url!=='/start'){
        const w=await engine.status(p.id);
        if(w.tenant!==c.tenant_id){res.writeHead(403).end();return;}
      }
      switch(req.url){
        case '/agents/run': {
          if(!c.roles.includes('inference:use')){res.writeHead(403).end();return;}
          result=await team.run(p.id,c.tenant_id,req.headers.authorization);break;
        }
        case '/draft': {
          if(!c.roles.includes('inference:use')){res.writeHead(403).end();return;}
          const w=await engine.status(p.id);
          if(w.state!=='awaiting_review'){res.writeHead(409).end();return;}
          const routePrompt='Suggest a billing review path for invoice '+w.invoice+', '+w.cents+' cents, reason '+w.reason+
            '. Return a JSON object with key path set to standard or manual_review. This is advisory; a human must approve any credit.';
          let path='manual_review';
          try {
            const routed=await fetch(process.env.PROXY_URL+'/v1/chat/completions',{
              method:'POST',headers:{'content-type':'application/json',authorization:req.headers.authorization},
              signal:AbortSignal.timeout(120000),body:JSON.stringify({model:'local',max_tokens:32,
                response_format:{type:'json_object'},messages:[{role:'user',content:routePrompt}]})});
            if(routed.ok){
              const routeResponse=await routed.json();
              const suggestion=JSON.parse(routeResponse.choices?.[0]?.message?.content??'');
              if(suggestion.path==='standard' || suggestion.path==='manual_review') path=suggestion.path;
            }
          } catch {} // An unavailable or invalid suggestion defaults to manual review.
          const prompt='Draft a concise reviewer note for invoice '+w.invoice+', '+w.cents+' cents, reason '+w.reason+'. State that human approval is required.';
          const model=await fetch(process.env.PROXY_URL+'/v1/chat/completions',{
            method:'POST',headers:{'content-type':'application/json',authorization:req.headers.authorization},
            signal:AbortSignal.timeout(120000),body:JSON.stringify({model:'local',max_tokens:96,
              messages:[{role:'user',content:prompt}]})});
          if(!model.ok){res.writeHead(502).end();return;}
          const response=await model.json();
          const text=response.choices?.[0]?.message?.content;
          if(typeof text!=='string' || !text.trim() || text.length>2000){res.writeHead(502).end();return;}
          const saved=await db.query("UPDATE ops_workflow SET draft_text=$2,draft_path=$3 WHERE id=$1 AND state='awaiting_review'",[p.id,text,path]);
          if(saved.rowCount!==1){res.writeHead(409).end();return;}
          result={draft:text,path,model:response.model,approval_required:true};break;
        }
        case '/start': result={id:await engine.start(c.tenant_id,p.invoice,p.cents,p.reason)};break;
        case '/tick': result=await engine.tick(p.id,c.roles.includes('billing:approve')?req.headers.authorization.slice(7):undefined,req.headers.authorization);break;
        case '/review':
          await engine.review(p.id,p.digest,c.sub,p.accept);
          if(p.accept) await engine.tick(p.id,req.headers.authorization.slice(7));
          result={ok:true};break;
        case '/status': result=await engine.status(p.id);break;
        default: res.writeHead(404).end();return;
      }
    } else {res.writeHead(404).end();return;}
    res.writeHead(200,{'content-type':'application/json','cache-control':'no-store'}).end(JSON.stringify(result));
  }catch{res.writeHead(400).end('Invalid request or unavailable workflow');}
}).listen(Number(process.env.PORT??8000),process.env.BIND_HOST??'0.0.0.0');


