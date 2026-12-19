// Uses the pinned native PostgreSQL binary from the billing harness.
import EmbeddedPostgres from '../packages/01-mcp-billing-gateway/native-cluster.mjs';
import {randomUUID} from 'node:crypto';
import {spawn} from 'node:child_process';
import {mkdtemp,readFile,readdir,rm} from 'node:fs/promises';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
const probe=net.createServer();
await new Promise(r=>probe.listen(0,'127.0.0.1',r));
const port=probe.address().port;
await new Promise(r=>probe.close(r));
const password=randomUUID();
const tempRoot=path.resolve(os.tmpdir());
const databaseDir=await mkdtemp(path.join(tempRoot,'portfolio-'));
const pg=new EmbeddedPostgres({port,password,databaseDir,
  authMethod:'scram-sha-256',persistent:true,onLog:()=>{},onError:()=>{}});
await pg.initialise();
await pg.start();
try{
 const db=pg.getPgClient();await db.connect();
 try {
   for(const file of (await readdir('infra/postgres/init')).filter(f=>f.endsWith('.sql')).sort()){
     await db.query(await readFile('infra/postgres/init/'+file,'utf8'));
   }
 } finally {await db.end();}
 const child=spawn(process.argv[2],['bench/service_tests.py'],{stdio:'inherit',
   env:{...process.env,DATABASE_URL:'postgresql://postgres:'+password+'@127.0.0.1:'+port+'/postgres'}});
 process.exitCode=await new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>resolve(code??1));});
}finally{
  await pg.stop();
  if(path.dirname(databaseDir)===tempRoot && path.basename(databaseDir).startsWith('portfolio-')){
    await rm(databaseDir,{recursive:true,force:true,maxRetries:10,retryDelay:250});
  }
}


