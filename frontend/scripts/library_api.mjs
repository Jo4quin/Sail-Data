import { readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { errorCode, setGeneration } from './observability.mjs';

const jsonHeaders = { 'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff' };
const reply = (res, req, code, body, headers) => {
  res.writeHead(code,{...jsonHeaders,...headers});
  res.end(req.method==='HEAD'?undefined:body);
};
const sha256 = content => createHash('sha256').update(content).digest('hex');

async function optionalJson(file) {
  try {
    return JSON.parse(await readFile(file,'utf8'));
  } catch { /* Prediction metadata is optional for existing replay sessions. */ }
  return null;
}

async function predictionManifest(directory) {
  const state=await optionalJson(join(directory,'predictor','current.json'));
  return state && /^[a-f0-9]{32}$/.test(state.run) && /^[a-f0-9]{64}$/.test(state.modelId)?state:null;
}

async function compatibleSessions(directory,catalog,state) {
  if (!state?.sourceHashes) return {};
  const report=await optionalJson(join(directory,'library',catalog.generation,'report.json'));
  const hashes=report?.source_sha256??{};
  const sources=Object.entries(state.sourceHashes);
  return sources.length===Object.keys(hashes).length && sources.every(([file,sha])=>hashes[file]===sha)
    ? report?.races??{} : {};
}

async function predictorStatus(directory,catalog) {
  const [state,failure]=await Promise.all([
    predictionManifest(directory),
    optionalJson(join(directory,'predictor','last-failure.json')),
  ]);
  if (!state?.monitor && !failure) return null;
  let current=state?.generation===catalog.generation;
  if (state?.monitor && !current) {
    const sessions=await compatibleSessions(directory,catalog,state);
    const analyzed=catalog.races.filter(race=>race.status==='analysis_ready');
    const published=state.sessionHashes??{};
    current=analyzed.length===Object.keys(published).length &&
      analyzed.every(({id})=>Object.hasOwn(published,id) && sessions[id]?.session_sha256===published[id]);
  }
  return {...state?.monitor,schemaVersion:1,modelId:state?.modelId??null,current,failedAt:failure?.at??null};
}

/** Only manifest-listed race files and public status are exposed. */
export function libraryApi(directory) {
  return async (req,res,url) => {
    const maneuvers=url.pathname.startsWith('/api/maneuvers/');
    const predictions=url.pathname.startsWith('/api/predictions/');
    if (url.pathname!=='/api/catalog' && !url.pathname.startsWith('/api/races/') && !maneuvers && !predictions) return false;
    try {
      const raw=await readFile(join(directory,'catalog.json'),'utf8');
      const catalog=JSON.parse(raw);
      if (catalog.schemaVersion!==1 || !/^\d{1,30}$/.test(catalog.generation) || !Array.isArray(catalog.races)) throw new Error('Invalid catalog');
      setGeneration(res,catalog.generation);
      if (url.pathname==='/api/catalog') {
        const predictor=await predictorStatus(directory,catalog);
        reply(res,req,200,predictor?JSON.stringify({...catalog,predictor}):raw);
        return true;
      }
      const prefix=predictions?'/api/predictions/':maneuvers?'/api/maneuvers/':'/api/races/';
      const id=decodeURIComponent(url.pathname.slice(prefix.length));
      const entry=/^[a-zA-Z0-9_-]{1,100}$/.test(id)?catalog.races.find(r=>r.id===id):null;
      if (!entry || catalog.exclusions?.some(r=>r.id===id)) {reply(res,req,404,'{"error":"race_not_found"}');return true;}
      if (url.searchParams.get('generation') && url.searchParams.get('generation')!==catalog.generation) {
        reply(res,req,409,'{"error":"catalog_changed"}');return true;
      }
      if (!['gps_ready','analysis_ready'].includes(entry.status)) {reply(res,req,409,'{"error":"race_unavailable"}');return true;}
      let manifest=!maneuvers&&entry.status==='analysis_ready'?await predictionManifest(directory):null;
      if (manifest&&!Object.hasOwn(manifest.races??{},id)) manifest=null;
      if (manifest&&manifest.generation!==catalog.generation) {
        const sessions=await compatibleSessions(directory,catalog,manifest);
        const expected=manifest.races[id]?.sessionSha256;
        if(!expected || sessions[id]?.session_sha256!==expected) manifest=null;
      }
      if(predictions){
        if(!manifest) {reply(res,req,404,'{"error":"predictions_unavailable"}');return true;}
        const file=join(directory,'predictor','runs',manifest.run,`${id}.predictions.json`);
        if((await stat(file)).size>8*1024*1024) throw new Error('Predictions too large');
        const content=await readFile(file);
        if(sha256(content)!==manifest.races[id].sha256) throw new Error('Prediction evidence mismatch');
        reply(res,req,200,content);
        return true;
      }
      const file=join(directory,'library',catalog.generation,`${id}${maneuvers?'.maneuvers':''}.json`);
      if ((await stat(file)).size>(maneuvers?64:32)*1024*1024) throw new Error('Session too large');
      const content=await readFile(file);
      if(maneuvers){
        const report=JSON.parse(await readFile(join(directory,'library',catalog.generation,'report.json'),'utf8'));
        if(sha256(content)!==report.races[id]?.maneuver_sha256)throw new Error('Maneuver evidence mismatch');
      }
      const headers=manifest&&sha256(content)===manifest.races[id].sessionSha256?{'X-Sail-Predictions':'1'}:undefined;
      reply(res,req,200,content,headers);
    } catch(error) {
      res.sailErrorCode=errorCode(error);
      reply(res,req,error.code==='ENOENT'?404:500,JSON.stringify({error:error.code==='ENOENT'?'library_not_connected':'library_unavailable'}));
    }
    return true;
  };
}
