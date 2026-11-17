import { readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';

const jsonHeaders = { 'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff' };
const reply = (res, req, code, body) => {
  res.writeHead(code,jsonHeaders);
  res.end(req.method==='HEAD'?undefined:body);
};

/** Only manifest-listed race files are exposed; reports and source paths stay local. */
export function libraryApi(directory) {
  return async (req,res,url) => {
    if (url.pathname!=='/api/catalog' && !url.pathname.startsWith('/api/races/')) return false;
    try {
      const raw=await readFile(join(directory,'catalog.json'),'utf8');
      const catalog=JSON.parse(raw);
      if (catalog.schemaVersion!==1 || !/^\d{1,30}$/.test(catalog.generation) || !Array.isArray(catalog.races)) throw new Error('Invalid catalog');
      if (url.pathname==='/api/catalog') {reply(res,req,200,raw);return true;}
      const id=decodeURIComponent(url.pathname.slice('/api/races/'.length));
      const entry=/^[a-zA-Z0-9_-]{1,100}$/.test(id)?catalog.races.find(r=>r.id===id):null;
      if (!entry || catalog.exclusions?.some(r=>r.id===id)) {reply(res,req,404,'{"error":"race_not_found"}');return true;}
      if (url.searchParams.get('generation') && url.searchParams.get('generation')!==catalog.generation) {
        reply(res,req,409,'{"error":"catalog_changed"}');return true;
      }
      if (!['gps_ready','analysis_ready'].includes(entry.status)) {reply(res,req,409,'{"error":"race_unavailable"}');return true;}
      const file=join(directory,'library',catalog.generation,`${id}.json`);
      if ((await stat(file)).size>32*1024*1024) throw new Error('Session too large');
      reply(res,req,200,await readFile(file));
    } catch(error) {
      reply(res,req,error.code==='ENOENT'?404:500,JSON.stringify({error:error.code==='ENOENT'?'library_not_connected':'library_unavailable'}));
    }
    return true;
  };
}
