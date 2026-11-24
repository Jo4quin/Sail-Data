import { validateLegSummary } from './leg-summary.js';

export const PALETTE = ['#137a69', '#e49c48', '#6b76ba', '#d57983', '#4988ae', '#8c9c63', '#aa7955', '#6c9b94'];
export const finite = value => typeof value === 'number' && Number.isFinite(value);
export const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' })[c]);
export const clock = seconds => {
  const n = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`;
};
export const number = (value, digits = 1) => finite(value) ? value.toLocaleString('es-AR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) : '—';
export const signed = value => finite(value) ? `${value > 0 ? '+' : ''}${number(value, 0)}` : '—';
export const mean = values => { const valid = values.filter(finite); return valid.length ? valid.reduce((a,b) => a+b,0) / valid.length : null; };

export function sampleAt(boat, seconds, maxAge = Infinity) {
  const points = boat.points;
  let low = 0, high = points.length;
  while (low < high) { const mid = (low + high) >>> 1; if (points[mid].t <= seconds) low = mid + 1; else high = mid; }
  const point = points[low - 1];
  const limit = point?.rankStatus != null ? Math.min(maxAge, (boat.frameSeconds??5)-0.001) : Math.min(maxAge,10);
  return point && seconds - point.t <= limit ? point : null;
}

export function validateSession(input) {
  const fail = message => { throw new Error(message); };
  if (!input || input.schemaVersion !== 1 || !Array.isArray(input.races) || !input.races.length) fail('El archivo debe usar schemaVersion: 1 e incluir al menos una regata.');
  if (input.races.length > 100) fail('Cargá hasta 100 regatas por archivo.');
  const ids = new Set(); let total = 0;
  const races = input.races.map(race => {
    if (!race || typeof race.id !== 'string' || !race.id || ids.has(race.id)) fail('Cada regata necesita un id único.');
    ids.add(race.id);
    if (!['demo','local'].includes(race.source?.kind)) fail('Indicá source.kind como demo o local.');
    if (!Array.isArray(race.boats) || !race.boats.length || race.boats.length > 200) fail('Cada regata debe tener entre 1 y 200 barcos.');
    const boatIds = new Set();
    const boats = race.boats.map((boat, index) => {
      if (typeof boat.id !== 'string' || !boat.id || boatIds.has(boat.id)) fail('Cada barco necesita un id único dentro de su regata.');
      boatIds.add(boat.id);
      if (!Array.isArray(boat.points) || !boat.points.length) fail(`Faltan posiciones para ${boat.id}.`);
      let previous = -Infinity;
      const points = boat.points.map(point => {
        if (++total > 300000) fail('El archivo supera 300.000 posiciones. Exportá un subconjunto.');
        if (!finite(point.t) || point.t < 0 || point.t <= previous || point.t > 86400) fail('Los tiempos deben ser únicos, crecientes y estar entre 0 y 86.400 segundos.');
        previous = point.t;
        if (!finite(point.x) || !finite(point.y) || Math.abs(point.x) > 1e7 || Math.abs(point.y) > 1e7) fail('Las posiciones x/y deben ser coordenadas locales válidas en metros.');
        for (const key of ['speedKnots','courseDeg','gainM','leg','sourceRecord']) if (point[key] != null && !finite(point[key])) fail(`El campo ${key} debe ser un número o null.`);
        for (const key of ['timestampMs','latitude','longitude','silverRecord','segmentId','gainPeers','gainAt','turnAngleDeg','legRank','rankComparedBoats','gapToLeaderM','positionsGained','gainStartMs','gainEndMs']) if (point[key] != null && !finite(point[key])) fail(`El campo ${key} debe ser un número o null.`);
        if (point.latitude != null && Math.abs(point.latitude) > 90) fail('Latitud fuera de rango.');
        if (point.longitude != null && Math.abs(point.longitude) > 180) fail('Longitud fuera de rango.');
        if (point.speedKnots != null && point.speedKnots < 0) fail('La velocidad no puede ser negativa.');
        if (point.leg != null && (!Number.isInteger(point.leg) || point.leg < 0)) fail('La pierna debe ser un entero no negativo o null.');
        for (const key of ['legRank','rankComparedBoats','positionsGained']) if (point[key] != null && !Number.isInteger(point[key])) fail(`El campo ${key} debe ser entero.`);
        if (point.legRank != null && (point.legRank < 1 || point.legRank > point.rankComparedBoats || point.rankStatus !== 'ranked')) fail('Puesto incompatible con la población comparada.');
        if (point.positionsGained != null && point.gainStatus !== 'computed') fail('Cambio de puestos sin ventana calculada.');
        if (race.analysis?.version === 'backend-fleet-30s-v1' && point.gainM != null && (point.gainStatus !== 'computed' || point.gainEndMs !== point.timestampMs || point.gainEndMs - point.gainStartMs !== 30000)) fail('Ganancia fuera de su ventana final de 30 segundos.');
        const backendFields = {};
        for (const key of ['legRank','rankComparedBoats','gapToLeaderM','positionsGained','gainStartMs','gainEndMs']) backendFields[key] = point[key] ?? null;
        for (const key of ['legType','rankStatus','rankMethod','gainStatus']) backendFields[key] = point[key] == null ? null : String(point[key]).slice(0,100);
        return { ...backendFields, t: point.t, x: point.x, y: point.y, speedKnots: point.speedKnots ?? null, courseDeg: finite(point.courseDeg) ? ((point.courseDeg % 360) + 360) % 360 : null, gainM: point.gainM ?? null, gainPeers: point.gainPeers ?? null, gainAt: point.gainAt ?? null, turnAngleDeg: point.turnAngleDeg ?? null, leg: point.leg ?? null, quality: String(point.quality ?? 'original').slice(0,100), speedQuality: String(point.speedQuality ?? 'unknown').slice(0,100), sourceRecord: point.sourceRecord ?? null, silverRecord: point.silverRecord ?? null, timestampMs: point.timestampMs ?? null, latitude: point.latitude ?? null, longitude: point.longitude ?? null, segmentId: point.segmentId ?? null, breakBefore: point.breakBefore === true, turnCandidate: point.turnCandidate === true };
      });
      return { id: boat.id, name: String(boat.name ?? boat.id).slice(0,100), sail: String(boat.sail ?? '').slice(0,40), color: PALETTE[index % PALETTE.length], frameSeconds:race.analysis?.version==='backend-fleet-30s-v1'&&[5,10,15,30].includes(race.source.samplingSeconds)?race.source.samplingSeconds:5, points };
    });
    const marks = (Array.isArray(race.marks) ? race.marks : []).slice(0,30).map(mark => {
      if (!finite(mark.x) || !finite(mark.y) || Math.abs(mark.x) > 1e7 || Math.abs(mark.y) > 1e7) fail('Las posiciones de las marcas deben ser válidas.');
      return { x: mark.x, y: mark.y, label: String(mark.label ?? '').slice(0,40), type: mark.type === 'start' ? 'start' : 'mark' };
    });
    const controls=(Array.isArray(race.controls)?race.controls:[]).slice(0,30).map(c=>{
      let last=-Infinity;
      if(!Array.isArray(c.positions)||c.positions.length>20000)fail('Posiciones de boyas inválidas.');
      const positions=c.positions.map(p=>{
        if(!finite(p.t)||p.t<0||p.t<=last||p.t>86400||!finite(p.x)||!finite(p.y)||Math.abs(p.x)>1e7||Math.abs(p.y)>1e7)fail('Posición de boya fuera de rango.');last=p.t;
        const endpoints=(Array.isArray(p.endpoints)?p.endpoints:[]).slice(0,2).map(e=>{
          if(!finite(e.x)||!finite(e.y)||Math.abs(e.x)>1e7||Math.abs(e.y)>1e7)fail('Extremo de línea inválido.');
          return {x:e.x,y:e.y};
        });
        return {t:p.t,x:p.x,y:p.y,endpoints};
      });
      return {id:String(c.id??'').slice(0,100),label:String(c.label??'').slice(0,40),type:['start','finish'].includes(c.type)?c.type:'mark',positions};
    });
    const windEstimates=(Array.isArray(race.windEstimates)?race.windEstimates:[]).slice(0,20000).map(w=>{
      if(!finite(w.t)||w.t<0||w.t>86400||!Number.isInteger(w.leg)||w.leg<0)fail('Tiempo/pierna de la estimación inválidos.');
      if(w.axisDeg!=null&&(!finite(w.axisDeg)||w.axisDeg<0||w.axisDeg>=180||!finite(w.spreadDeg)||w.spreadDeg<0))fail('Eje o dispersión inválidos.');
      return {t:w.t,leg:w.leg,axisDeg:w.axisDeg??null,spreadDeg:w.spreadDeg??null,boatCount:finite(w.boatCount)?w.boatCount:0,sampleCount:finite(w.sampleCount)?w.sampleCount:0,reason:String(w.reason??'Sin señal suficiente').slice(0,200),status:w.axisDeg!=null?'experimental':'insufficient',directionValidated:false};
    }).sort((a,b)=>a.t-b.t);
    let lastWind = -Infinity;
    const backendWind = (Array.isArray(race.backendWind) ? race.backendWind : []).map(w => {
      if (!finite(w.t) || w.t < 0 || w.t > 86400 || w.t <= lastWind) fail('Tiempos de viento inválidos.');
      lastWind = w.t;
      for (const key of ['fromDeg','avgFromDeg']) if (w[key] != null && (!finite(w[key]) || w[key] < 0 || w[key] >= 360)) fail('Dirección de viento inválida.');
      if (!Number.isInteger(w.boatCount) || w.boatCount < 0 || (w.ageS != null && (!finite(w.ageS) || w.ageS < 0))) fail('Soporte o antigüedad del viento inválidos.');
      return {t:w.t,fromDeg:w.fromDeg??null,avgFromDeg:w.avgFromDeg??null,boatCount:w.boatCount,ageS:w.ageS??null,source:String(w.source??'unavailable').slice(0,100),referenceLeg:w.referenceLeg??null,avgStatus:String(w.avgStatus??'unavailable').slice(0,100)};
    });
    return {
      id: race.id, name: String(race.name ?? 'Regata importada').slice(0,100), event: String(race.event ?? 'Sesión local').slice(0,150), date: String(race.date ?? '').slice(0,40), location: String(race.location ?? 'Recorrido local').slice(0,100), className: String(race.className ?? 'Vela').slice(0,50),
      startUtc: String(race.startUtc ?? '').slice(0,40), raceStartUtc: String(race.raceStartUtc ?? '').slice(0,40),
      legSummary: validateLegSummary(race.legSummary),
      source: { kind: race.source.kind, label: String(race.source.label ?? 'Archivo local').slice(0,200), processingMode: String(race.source.processingMode ?? 'retrospective').slice(0,100), schema: String(race.source.schema ?? '').slice(0,100), backendCommit: String(race.source.backendCommit ?? '').slice(0,40), silverSha256: String(race.source.silverSha256 ?? '').slice(0,64), bronzeTelemetrySha256: String(race.source.bronzeTelemetrySha256 ?? '').slice(0,64), datasetGeneratedAt: String(race.source.datasetGeneratedAt ?? '').slice(0,40), datasetRaceCount: Number.isInteger(race.source.datasetRaceCount) ? race.source.datasetRaceCount : null, fleetSize: Number.isInteger(race.source.fleetSize) ? race.source.fleetSize : null, synchronizationSeconds: finite(race.source.synchronizationSeconds) ? race.source.synchronizationSeconds : null, samplingSeconds: finite(race.source.samplingSeconds) ? race.source.samplingSeconds : null },
      boats, marks, controls, windEstimates, backendWind, analysis:['gps-descriptive-1','backend-fleet-30s-v1','gps-prepared-v1'].includes(race.analysis?.version)?{version:race.analysis.version,description:String(race.analysis.description??'').slice(0,300),reference:race.analysis.reference&&Number.isInteger(race.analysis.reference.leg_index)&&race.analysis.reference.leg_index>=0?{leg_index:race.analysis.reference.leg_index,confirmation:String(race.analysis.reference.confirmation??'').slice(0,500)}:null}:null, duration: Math.max(...boats.map(b => b.points.at(-1).t)),
      wind: race.source.kind === 'demo' && finite(race.wind?.axisDeg) ? { axisDeg: race.wind.axisDeg, status: 'demo' } : null,
    };
  });
  return { schemaVersion: 1, races };
}

export function matchesLeg(point, leg) {
  return leg === 'all' || (leg === 'confirmed' ? finite(point.leg) : point.leg === Number(leg));
}

export function findMoments(boat, leg = 'all') {
  const points = boat.points.filter(p => matchesLeg(p, leg));
  const valid = points.filter(p => finite(p.gainM));
  const candidates = [];
  if (valid.length) {
    const max = valid.reduce((a,b) => a.gainM > b.gainM ? a : b);
    const min = valid.reduce((a,b) => a.gainM < b.gainM ? a : b);
    if (max.gainM > 0) candidates.push({ ...max, type: 'gain', title: 'Mayor ganancia relativa' });
    if (min.gainM < 0) candidates.push({ ...min, type: 'loss', title: 'Mayor pérdida relativa' });
  }
  for (const point of points.filter(p=>p.turnCandidate).sort((a,b)=>(b.turnAngleDeg??0)-(a.turnAngleDeg??0))) {
    if (candidates.filter(p=>p.type==='turn').length<2 && !candidates.some(p => p.type === 'turn' && Math.abs(p.t-point.t) < 90)) candidates.push({ ...point, type: 'turn', title: 'Cambio de rumbo GPS' });
  }
  return candidates.sort((a,b) => a.t-b.t).slice(0,6);
}

export function controlsAt(race,time) {
  return [...race.marks,...(race.controls??[]).flatMap(c=>{const age=isBackend(race)?(race.source.samplingSeconds??5)-0.001:5;const p=c.positions.filter(p=>p.t<=time&&time-p.t<=age).at(-1);return p?[{...c,...p}]:[];})];
}
export const isGpsOnly = race => race.analysis?.version === 'gps-prepared-v1';
export const isBackend = race => race.analysis?.version === 'backend-fleet-30s-v1';
export const gainHorizon = race => isBackend(race) ? 30 : 60;
export function windAt(race,time,leg) {
  if (isBackend(race)) return (race.backendWind??[]).filter(w=>w.t<=time&&time-w.t<(race.source.samplingSeconds??5)).at(-1)??null;
  if(!finite(leg))return null;
  return (race.windEstimates??[]).filter(w=>w.leg===leg&&w.t<=time&&time-w.t<=30).at(-1)??null;
}

export function csvSummary(race, selectedIds) {
  const cell = value => { let text = String(value ?? ''); if (/^[=+@\-]/.test(text)) text = `'${text}`; return `"${text.replaceAll('"','""')}"`; };
  const rows = [['regata','origen','barco','vela','velocidad_media_kn','velocidad_max_kn','posiciones',`ganancia_max_${gainHorizon(race)}s_m`,'puestos_ganados_max_en_grupo','alcance_puesto']];
  for (const boat of race.boats.filter(b => selectedIds.includes(b.id))) {
    const speeds = boat.points.map(p => p.speedKnots).filter(finite), gains = boat.points.map(p => p.gainM).filter(finite);
    rows.push([race.name,race.source.kind,boat.name,boat.sail,mean(speeds),speeds.length ? Math.max(...speeds) : null,boat.points.length,gains.length ? Math.max(...gains) : null,boat.points.some(p=>finite(p.positionsGained))?Math.max(...boat.points.map(p=>p.positionsGained).filter(finite)):null,isBackend(race)?'pierna; cambio en grupo fijo':'sin puesto']);
  }
  return '\uFEFF' + rows.map(row => row.map(cell).join(',')).join('\r\n');
}
