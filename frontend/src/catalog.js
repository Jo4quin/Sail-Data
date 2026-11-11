import { escapeHtml as h } from './domain.js';

export const statusLabel = status => ({analysis_ready:'Puestos y ganancias',gps_ready:'GPS disponible',unavailable:'No disponible'})[status]??'Pendiente';

export function groupCatalog(catalog, search='', event='all', status='all') {
  const needle=search.toLocaleLowerCase().trim(), groups=new Map();
  for (const race of catalog.races) {
    if (event!=='all'&&race.eventId!==event || status!=='all'&&race.status!==status) continue;
    if (!`${race.name} ${race.event} ${race.className} ${race.date}`.toLocaleLowerCase().includes(needle)) continue;
    if (!groups.has(race.eventId)) groups.set(race.eventId,{id:race.eventId,name:race.event,races:[]});
    groups.get(race.eventId).races.push(race);
  }
  return [...groups.values()];
}

export function previewSvg(entry) {
  if (!entry.preview?.length) return '<div class="catalog-no-preview">Sin recorrido disponible</div>';
  const xs=entry.preview.map(p=>p.x),ys=entry.preview.map(p=>p.y);
  const minX=Math.min(...xs),minY=Math.min(...ys),maxX=Math.max(...xs),maxY=Math.max(...ys);
  const scale=Math.min(260/Math.max(1,maxX-minX),120/Math.max(1,maxY-minY));
  const points=entry.preview.map(p=>`${(160+(p.x-(minX+maxX)/2)*scale).toFixed(1)},${(80-(p.y-(minY+maxY)/2)*scale).toFixed(1)}`).join(' ');
  return `<svg viewBox="0 0 320 160" role="img" aria-label="Traza GPS muestreada de ${h(entry.name)}"><rect width="320" height="160" fill="#edf5f5"/><polyline points="${points}" fill="none" stroke="#388d7a" stroke-width="1.5" stroke-linejoin="round"/></svg>`;
}
