import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile, readFile, rename, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { validateCatalog, loadCatalog, loadCatalogRace } from '../src/session.js';
import { groupCatalog } from '../src/catalog.js';
import { libraryApi } from '../scripts/library_api.mjs';

const entry=(id,eventId,status='gps_ready')=>({id,eventId,event:'Mismo nombre',name:id,date:'2026-01-01',status,preview:[]});
const catalog=()=>({schemaVersion:1,generation:'123',activeRaceCount:3,eventCount:2,defaultRaceId:'a',races:[entry('a','e1'),entry('b','e2'),entry('c','e2','unavailable')],exclusions:[{id:'excluded'}]});
const session=id=>({schemaVersion:1,races:[{id,source:{kind:'local'},analysis:{version:'gps-prepared-v1'},boats:[{id:'boat',points:[{t:0,x:0,y:0}]}]}]});

test('catalog preserves distinct championship identities and filters availability',()=>{
  const c=validateCatalog(catalog());
  assert.equal(groupCatalog(c).length,2);
  assert.deepEqual(groupCatalog(c,'','e2','gps_ready')[0].races.map(r=>r.id),['b']);
  assert.equal(groupCatalog(c,'nonexistent').length,0);
  const duplicate=catalog();duplicate.races[1].id='a';
  assert.throws(()=>validateCatalog(duplicate),/identidad/);
  const excluded=catalog();excluded.exclusions=[{id:'a'}];
  assert.throws(()=>validateCatalog(excluded),/excluida/);
  const invalid=catalog();invalid.races[0].preview=[{x:Infinity,y:1}];
  assert.throws(()=>validateCatalog(invalid),/previa/);
});

test('race loader fetches only selected race and rejects wrong identity or metrics',async()=>{
  const c=validateCatalog(catalog()),calls=[];
  const fetcher=async url=>{calls.push(url);return {ok:true,json:async()=>session('b')};};
  const loaded=await loadCatalogRace(c,'b',fetcher);
  assert.deepEqual(calls,['./api/races/b?generation=123']);
  assert.equal(loaded.races[0].boats[0].points[0].gainM,null);
  await assert.rejects(loadCatalogRace(c,'a',fetcher),/corresponde/);
  const wrong=session('b');wrong.races[0].analysis.version='backend-fleet-30s-v1';
  await assert.rejects(loadCatalogRace(c,'b',async()=>({ok:true,json:async()=>wrong})),/métricas/);
  await assert.rejects(loadCatalogRace(c,'c',fetcher),/disponible/);
  await assert.rejects(loadCatalogRace(c,'b',async()=>({status:409})),/Recargá/);
  assert.equal(await loadCatalog(async()=>({status:404})),null);
  await assert.rejects(loadCatalog(async()=>({status:500})),/catálogo/);
});

test('library API serves only listed ready sessions from the current generation',async t=>{
  const dir=await mkdtemp(join(tmpdir(),'sail-library-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  await mkdir(join(dir,'library','123'),{recursive:true});
  await writeFile(join(dir,'catalog.json'),JSON.stringify(catalog()));
  for(const id of ['a','excluded','unlisted'])await writeFile(join(dir,'library','123',`${id}.json`),JSON.stringify(session(id)));
  const api=libraryApi(dir);
  async function request(path,method='GET'){
    const result={};
    const handled=await api({method},{setHeader(name,value){result[name]=value;},writeHead(code,headers){Object.assign(result,{code,headers});},end(body){result.body=body?.toString();}},new URL(path,'http://local'));
    return {...result,handled};
  }
  assert.equal((await request('/api/catalog')).code,200);
  assert.equal(JSON.parse((await request('/api/races/a?generation=123')).body).races[0].id,'a');
  assert.equal((await request('/api/races/a?generation=456')).code,409);
  assert.equal((await request('/api/races/c')).code,409);
  for(const id of ['excluded','unlisted','%2E%2E%2Freport'])assert.equal((await request(`/api/races/${id}`)).code,404);
  assert.equal((await request('/api/races/a','HEAD')).body,undefined);
  assert.equal((await request('/api/session')).handled,false);
  const evidence=JSON.stringify({version:'maneuvers-1',raceId:'a',events:[]});
  await writeFile(join(dir,'library','123','a.maneuvers.json'),evidence);
  await writeFile(join(dir,'library','123','report.json'),JSON.stringify({races:{a:{maneuver_sha256:createHash('sha256').update(evidence).digest('hex')}}}));
  assert.equal((await request('/api/maneuvers/a?generation=123')).body,evidence);
  assert.equal((await request('/api/maneuvers/a?generation=456')).code,409);
  assert.equal((await request('/api/maneuvers/excluded')).code,404);
  await writeFile(join(dir,'library','123','a.maneuvers.json'),evidence+' ');
  assert.equal((await request('/api/maneuvers/a')).code,500);
});

test('predictor status reports the latest failure and compatible races still serve estimates',async t=>{
  const dir=await mkdtemp(join(tmpdir(),'sail-predictor-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const generation=join(dir,'library','123');
  const run='a'.repeat(32),modelId='b'.repeat(64);
  const predictor=join(dir,'predictor'),output=join(predictor,'runs',run);
  await mkdir(generation,{recursive:true});
  await mkdir(output,{recursive:true});
  const c=catalog();
  c.races[0].status='analysis_ready';
  const raceContent=JSON.stringify(session('a')),predictions='{"schemaVersion":1}';
  const digest=value=>createHash('sha256').update(value).digest('hex');
  const sessionSha256=digest(raceContent);
  const sourceHashes={'telemetry.csv.gz':'input'};
  await writeFile(join(dir,'catalog.json'),JSON.stringify(c));
  await writeFile(join(generation,'a.json'),raceContent);
  const evidence={source_sha256:sourceHashes,races:{a:{session_sha256:sessionSha256}}};
  await writeFile(join(generation,'report.json'),JSON.stringify(evidence));
  await writeFile(join(output,'a.predictions.json'),predictions);
  await writeFile(join(predictor,'current.json'),JSON.stringify({
    generation:'122',run,modelId,sourceHashes,sessionHashes:{a:sessionSha256},
    races:{a:{sessionSha256,sha256:digest(predictions)}},monitor:{decision:'retained'},
  }));
  await writeFile(join(predictor,'last-failure.json'),JSON.stringify({at:'2026-11-22T15:00:00Z',error:'local diagnostic'}));
  const api=libraryApi(dir);
  const get=async path=>{
    const res={};
    await api({method:'GET'},{setHeader(){},writeHead(code,headers){Object.assign(res,{code,headers});},end(body){res.body=body?.toString();}},new URL(path,'http://local'));
    return res;
  };
  const status=JSON.parse((await get('/api/catalog')).body).predictor;
  assert.deepEqual(status,{schemaVersion:1,decision:'retained',modelId,current:true,failedAt:'2026-11-22T15:00:00Z'});
  assert.equal((await get('/api/races/a')).headers['X-Sail-Predictions'],'1');
  assert.equal((await get('/api/predictions/a')).body,predictions);
  // Restore a known publication after a damaged pointer; replay stays available.
  const pointer=join(predictor,'current.json'),snapshot=await readFile(pointer);
  await writeFile(pointer,'{');
  assert.equal((await get('/api/predictions/a')).code,404);
  assert.equal((await get('/api/races/a')).code,200);
  await writeFile(pointer+'.restore',snapshot);
  await rename(pointer+'.restore',pointer);
  assert.equal((await get('/api/predictions/a')).body,predictions);
  assert.equal(JSON.parse((await get('/api/catalog')).body).predictor.modelId,modelId);
  evidence.source_sha256={'telemetry.csv.gz':'changed'};
  await writeFile(join(generation,'report.json'),JSON.stringify(evidence));
  assert.equal((await get('/api/predictions/a')).code,404);
  assert.equal(JSON.parse((await get('/api/catalog')).body).predictor.current,false);
});
