import { readFile, mkdir, writeFile, rename, unlink } from 'node:fs/promises';
import { join } from 'node:path';
import { randomUUID } from 'node:crypto';
import { defaultReview, validateReview } from '../src/review.js';
import { errorCode, setGeneration } from './observability.mjs';

// Local-only review. TODO(team-collaboration): authenticated teams/invitations,
// shared permissions for coach and sailor, synchronization and notifications.
// Typed author/recipient names here are labels, never authenticated identities.
export function reviewApi(directory, reviewDirectory = join(directory, 'reviews')) {
  const queues=new Map();
  const send=(req,res,status,body)=>{res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:JSON.stringify(body));};
  async function read(file){try{return validateReview(JSON.parse(await readFile(file,'utf8')));}catch(e){if(e.code==='ENOENT')return defaultReview();throw e;}}
  return async(req,res,url)=>{
    if(!url.pathname.startsWith('/api/reviews/'))return false;
    if(!['GET','HEAD','PUT'].includes(req.method)){res.writeHead(405,{Allow:'GET, HEAD, PUT'}).end();return true;}
    const id=decodeURIComponent(url.pathname.slice('/api/reviews/'.length));
    if(!/^[a-zA-Z0-9_-]{1,100}$/.test(id)){send(req,res,404,{error:'race_not_found'});return true;}
    try{
      const catalog=JSON.parse(await readFile(join(directory,'catalog.json'),'utf8'));
      setGeneration(res,catalog.generation);
      const entry=catalog.races.find(r=>r.id===id&&['gps_ready','analysis_ready'].includes(r.status));
      if(!entry||catalog.exclusions?.some(r=>r.id===id)){send(req,res,404,{error:'race_not_found'});return true;}
      const file=join(reviewDirectory,`${id}.json`);
      if(req.method!=='PUT'){send(req,res,200,await read(file));return true;}
      const host=req.headers.host??'';
      if(!/^(127\.0\.0\.1|localhost):\d+$/.test(host)||req.headers.origin!==`http://${host}`||(req.headers['content-type']??'').split(';')[0]!=='application/json'){
        send(req,res,403,{error:'local_origin_required'});return true;
      }
      const chunks=[];let bytes=0;
      for await(const chunk of req){bytes+=chunk.length;if(bytes>1024*1024){send(req,res,413,{error:'review_too_large'});return true;}chunks.push(chunk);}
      let incoming;
      try{incoming=validateReview(JSON.parse(Buffer.concat(chunks).toString('utf8')),entry.duration??86400);}catch{send(req,res,400,{error:'invalid_review'});return true;}
      const previous=queues.get(id)??Promise.resolve();
      const operation=previous.catch(()=>{}).then(async()=>{
        const current=await read(file);
        if(incoming.revision!==current.revision){send(req,res,409,{error:'review_changed'});return;}
        const next={...incoming,revision:current.revision+1};
        await mkdir(reviewDirectory,{recursive:true});
        const temporary=join(reviewDirectory,`${id}.${randomUUID()}.partial`);
        try{await writeFile(temporary,JSON.stringify(next),'utf8');await rename(temporary,file);}finally{await unlink(temporary).catch(e=>{if(e.code!=='ENOENT')throw e;});}
        send(req,res,200,next);
      });
      queues.set(id,operation);
      try{await operation;}finally{if(queues.get(id)===operation)queues.delete(id);}
    }catch(e){res.sailErrorCode=errorCode(e);send(req,res,e.code==='ENOENT'?404:500,{error:e.code==='ENOENT'?'library_not_connected':'review_unavailable'});}
    return true;
  };
}
