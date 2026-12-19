import pg from 'pg';
import {readFile} from 'node:fs/promises';
import {Workflow,gateway} from './engine.mjs';
const [cmd,...args]=process.argv.slice(2);
if (!process.env.DATABASE_URL) throw Error('Set DATABASE_URL for the workflow database');
const db=new pg.Pool({connectionString:process.env.DATABASE_URL});
const engine=new Workflow(db,gateway(process.env.GATEWAY_URL??'http://127.0.0.1:8000/mcp'));
try {
  switch(cmd){
    case 'init': await db.query(await readFile(new URL('./schema.sql',import.meta.url),'utf8')); break;
    case 'start': console.log(await engine.start(args[0],args[1],Number(args[2]),args[3])); break;
    case 'status': console.log(await engine.status(args[0])); break;
    case 'tick': console.log(await engine.tick(args[0])); break;
    case 'review':
      if (!['approve','reject'].includes(args[3])) throw Error('Expected approve or reject');
      await engine.review(args[0],args[1],args[2],args[3]==='approve'); break;
    default: throw Error('Choose init, start, status, tick or review');
  }
} finally { await db.end(); }
