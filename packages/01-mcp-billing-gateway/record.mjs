import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {writeFile,mkdir} from 'node:fs/promises';
import {setTimeout as sleep} from 'node:timers/promises';
const start=performance.now();
const lines=[JSON.stringify({version:2,width:110,height:32,title:'Billing gateway | live contention and recovery'})];
function line(s){
  lines.push(JSON.stringify([(performance.now()-start)/1000,'o',s+'\r\n']));
  console.log(s);
}
line('$ npm run bench');
const child=spawn(process.execPath,['bench.mjs'],{stdio:['ignore','pipe','inherit']});
createInterface({input:child.stdout}).on('line',line);
const status=await new Promise(resolve=>child.on('close',resolve));
if(status!==0) process.exit(status??1);
await sleep(Math.max(0,90000-(performance.now()-start)));
line('Run complete.');
await mkdir('artifacts',{recursive:true});
await writeFile('artifacts/walkthrough.cast',lines.join('\n')+'\n');
