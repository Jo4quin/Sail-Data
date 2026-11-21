/** Validate every independently served race, its digest and availability label. */
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { validateCatalog } from '../src/session.js';
import { validateSession } from '../src/domain.js';
import { validateManeuvers } from '../src/maneuvers.js';

const outputArg=process.argv.indexOf('--output');
if(outputArg>=0&&!process.argv[outputArg+1])throw new Error('Missing --output directory');
const local=resolve(outputArg>=0?process.argv[outputArg+1]:process.env.SAIL_DATA_DIR||resolve(import.meta.dirname,'../.local'));
const raw=JSON.parse(await readFile(resolve(local,'catalog.json'),'utf8'));
const catalog=validateCatalog(raw);
const dir=resolve(local,'library',catalog.generation);
const report=JSON.parse(await readFile(resolve(dir,'report.json'),'utf8'));
if(report.generation!==catalog.generation)throw new Error('Evidence generation mismatch');
const counts={races:0,championships:catalog.eventCount,gps:0,analysis:0,unavailable:0,points:0,maxSessionBytes:0,maneuverAnalyses:0,maneuvers:0,marks:0};
for(const entry of catalog.races){
  counts.races++;
  if(entry.status==='unavailable'){counts.unavailable++;continue;}
  const content=await readFile(resolve(dir,`${entry.id}.json`));
  if(content.length>32*1024*1024)throw new Error(`Oversize ${entry.id}`);
  const evidence=report.races[entry.id];
  if(createHash('sha256').update(content).digest('hex')!==evidence.session_sha256)throw new Error(`Digest mismatch ${entry.id}`);
  const session=validateSession(JSON.parse(content));
  if(session.races.length!==1 || session.races[0].id!==entry.id)throw new Error(`Wrong identity ${entry.id}`);
  const race=session.races[0];
  if(evidence.maneuver_sha256||process.argv.includes('--require-maneuvers')){
    const bytes=await readFile(resolve(dir,`${entry.id}.maneuvers.json`));
    if(bytes.length>64*1024*1024||createHash('sha256').update(bytes).digest('hex')!==evidence.maneuver_sha256)throw new Error(`Maneuver evidence mismatch ${entry.id}`);
    const analysis=validateManeuvers(JSON.parse(bytes),entry.id);
    counts.maneuverAnalyses++;counts.maneuvers+=analysis.events.length;counts.marks+=analysis.marks.length;
  }
  const points=race.boats.reduce((n,b)=>n+b.points.length,0);
  if(race.source.kind!=='local'||race.boats.length!==entry.boatCount||points!==evidence.points)throw new Error(`Wrong metadata ${entry.id}`);
  if(entry.status==='gps_ready'){
    counts.gps++;
    if(race.analysis?.version!=='gps-prepared-v1'||race.wind!==null||race.boats.some(b=>b.points.some(p=>p.gainM!==null||p.legRank!==null)))throw new Error(`Unverified metrics ${entry.id}`);
  }else{
    counts.analysis++;
    if(race.analysis?.version!=='backend-fleet-30s-v1')throw new Error(`Missing analysis ${entry.id}`);
  }
  counts.points+=points;counts.maxSessionBytes=Math.max(counts.maxSessionBytes,content.length);
}
if(counts.points!==report.counts.exported_points)throw new Error('Wrong total point count');
console.log(JSON.stringify(counts,null,2));
