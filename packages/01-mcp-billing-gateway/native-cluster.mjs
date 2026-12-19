import EmbeddedPostgres from 'embedded-postgres';
import { spawn } from 'node:child_process';

import { fileURLToPath } from 'node:url';
import { rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';

// pg_ctl waits for a clean shutdown on Windows. Killing a postmaster process
// tree can leave a child holding an inherited output pipe on this platform.
export default class NativeCluster extends EmbeddedPostgres {
  constructor(options) {
    super(options);
    this.clusterOptions=options;
  }
  async control(args){
    const executable=fileURLToPath(new URL('./node_modules/@embedded-postgres/windows-x64/native/bin/pg_ctl.exe',import.meta.url));
    await new Promise((resolve,reject)=>{
      const child=spawn(executable,['-D',this.clusterOptions.databaseDir,'-w','-t','60',...args],
        {windowsHide:true,stdio:'ignore'});
      child.once('error',reject);
      child.once('exit',code=>code===0?resolve():reject(Error('pg_ctl failed: '+code)));
    });
  }
  async start(){
    if(process.platform!=='win32') return super.start();
    const {databaseDir,port}=this.clusterOptions;
    await this.control(['-l',path.join(databaseDir,'bench.log'),'-o',`-p ${port} -c listen_addresses=127.0.0.1 -c statement_timeout=10000`,'start']);
    this.windowsStarted=true;
  }
  async stop(){
    if(process.platform!=='win32') return super.stop();
    if(!this.windowsStarted) return;
    await this.control(['-m','fast','stop']);
    this.windowsStarted=false;
    const {databaseDir,persistent}=this.clusterOptions;
    if(!persistent && path.dirname(databaseDir)===path.resolve(os.tmpdir()) && path.basename(databaseDir).startsWith('billing-bench-')){
      await rm(databaseDir,{recursive:true,force:true,maxRetries:10,retryDelay:250});
    }
  }
}

