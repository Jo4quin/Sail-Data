import { validateSession } from './domain.js';
import { validatePredictions } from './predictions.js';

export function validateCatalog(input) {
  if (input?.schemaVersion!==1 || !/^\d{1,30}$/.test(input.generation) || !Array.isArray(input.races) || !input.races.length || input.races.length>1000) throw new Error('El catálogo de regatas no es válido.');
  const ids=new Set();
  const races=input.races.map(r=>{
    if (typeof r.id!=='string' || !/^[a-zA-Z0-9_-]{1,100}$/.test(r.id) || ids.has(r.id) || !['analysis_ready','gps_ready','unavailable'].includes(r.status) || typeof r.eventId!=='string') throw new Error('La identidad o disponibilidad de una regata no es válida.');
    ids.add(r.id);
    const preview=(Array.isArray(r.preview)?r.preview:[]).slice(0,60).map(p=>{
      if (![p.x,p.y].every(n=>typeof n==='number'&&Number.isFinite(n)&&Math.abs(n)<=1e7)) throw new Error('Vista previa de recorrido inválida.');
      return {x:p.x,y:p.y};
    });
    return {id:r.id,eventId:r.eventId.slice(0,100),event:String(r.event??'Campeonato').slice(0,200),name:String(r.name??'Regata').slice(0,100),date:String(r.date??'').slice(0,10),className:String(r.className??'Vela').slice(0,100),status:r.status,reason:String(r.reason??'').slice(0,300),boatCount:Number.isInteger(r.boatCount)&&r.boatCount>=0?r.boatCount:0,duration:typeof r.duration==='number'&&Number.isFinite(r.duration)&&r.duration>=0?r.duration:null,preview};
  });
  if (input.exclusions?.some(e=>ids.has(e.id))) throw new Error('El catálogo incluye una regata excluida.');
  if (input.activeRaceCount!==races.length || input.eventCount!==new Set(races.map(r=>r.eventId)).size) throw new Error('Los conteos del catálogo no coinciden.');
  return {generation:input.generation,races,sourceRaceCount:input.sourceRaceCount,activeRaceCount:races.length,eventCount:input.eventCount,defaultRaceId:races.some(r=>r.id===input.defaultRaceId&&r.status!=='unavailable')?input.defaultRaceId:races.find(r=>r.status!=='unavailable')?.id??null,predictor:input.predictor?.schemaVersion===1?input.predictor:null};
}

export async function loadCatalog(fetcher=fetch) {
  const response=await fetcher('./api/catalog',{cache:'no-store'});
  if (response.status===404) return null; // Compatibility with a single-session install.
  if (!response.ok) throw new Error('No se pudo abrir el catálogo de regatas.');
  return validateCatalog(await response.json());
}

export async function loadCatalogRace(catalog,id,fetcher=fetch) {
  const entry=catalog.races.find(r=>r.id===id);
  if (!entry || entry.status==='unavailable') throw new Error(entry?.reason||'La regata no está disponible.');
  const response=await fetcher(`./api/races/${encodeURIComponent(id)}?generation=${encodeURIComponent(catalog.generation)}`,{cache:'no-store'});
  if (response.status===409) throw new Error('La biblioteca cambió. Recargá la página para abrir su versión actual.');
  if (!response.ok) throw new Error('No se pudo cargar esta regata. Podés volver a intentarlo.');
  const session=validateSession(await response.json());
  if (session.races.length!==1 || session.races[0].id!==id || session.races[0].source.kind!=='local') throw new Error('La sesión no corresponde a la regata seleccionada.');
  const version=session.races[0].analysis?.version;
  if ((entry.status==='analysis_ready' && version!=='backend-fleet-30s-v1') || (entry.status==='gps_ready' && version!=='gps-prepared-v1')) throw new Error('Las métricas no coinciden con el estado del catálogo.');
  if (version==='backend-fleet-30s-v1' && response.headers?.get('X-Sail-Predictions')==='1') {
    try {
      const predictionResponse=await fetcher(`./api/predictions/${encodeURIComponent(id)}?generation=${encodeURIComponent(catalog.generation)}`,{cache:'no-store'});
      if (predictionResponse.ok) session.races[0].predictions=validatePredictions(await predictionResponse.json(),session.races[0]);
    } catch { /* The observed metrics are available independently. */ }
  }
  return session;
}

/** A failed real-data connection must never quietly become a synthetic session. */
export async function loadConnectedSession(fetcher = fetch) {
  const response = await fetcher('./api/session', { cache: 'no-store' });
  if (response.status === 404) throw new Error('Todavía no hay una regata real conectada. Prepará los datos con npm run connect y reiniciá el servidor.');
  if (!response.ok) throw new Error('No se pudo leer la sesión local. Revisá el servidor y volvé a intentar.');
  const session = validateSession(await response.json());
  if (session.races.some(r => r.source.kind !== 'local')) throw new Error('La conexión local debe contener datos reales. La demo se abre por separado.');
  return session;
}
