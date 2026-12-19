import http from 'node:http';
import pg from 'pg';
import {Workflow,gateway} from './engine.mjs';
const db=new pg.Pool({connectionString:process.env.DATABASE_URL,options:'-c search_path=revenue_ops'});
const engine=new Workflow(db,gateway(process.env.GATEWAY_URL));
http.createServer(async(req,res)=>{
  try{
    let result;
    if(req.method==='GET' && req.url==='/health') result={ok:(await db.query('select 1')).rowCount===1};
    else if(req.method==='POST'){
      let raw='';
      for await(const part of req){raw+=part;if(raw.length>8192)throw Error('Body too large');}
      const p=JSON.parse(raw);
      switch(req.url){
        case '/start': result={id:await engine.start(p.tenant,p.invoice,p.cents,p.reason)};break;
        case '/tick': result=await engine.tick(p.id);break;
        case '/review': await engine.review(p.id,p.digest,p.reviewer,p.accept);result={ok:true};break;
        case '/status': result=await engine.status(p.id);break;
        default: res.writeHead(404).end();return;
      }
    } else {res.writeHead(404).end();return;}
    res.writeHead(200,{'content-type':'application/json','cache-control':'no-store'}).end(JSON.stringify(result));
  }catch{res.writeHead(400).end('Invalid request or unavailable workflow');}
}).listen(Number(process.env.PORT??8000),process.env.BIND_HOST??'0.0.0.0');

