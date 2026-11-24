import { escapeHtml as h, finite, sampleAt, number, clock, controlsAt, gainHorizon, isBackend, matchesLeg } from './domain.js';

export function mapSvg(race, state, miniature = false) {
  const width = 920, height = 540;
  const wind = !miniature && isBackend(race)
    ? race.backendWind?.findLast(w => w.t <= state.time && finite(w.fromDeg)) : null;
  const demoAxis = !miniature && race.source.kind === 'demo' ? race.wind?.axisDeg : null;
  const bearing = wind?.fromDeg ?? demoAxis ?? 0;
  const angle = bearing * Math.PI / 180;
  const cos = Math.cos(angle), sin = Math.sin(angle);
  const rotateX = p => p.x * cos - p.y * sin;
  const rotateY = p => p.x * sin + p.y * cos;
  let orientation = 'Norte hacia arriba';
  if (wind) {
    orientation = state.time - wind.t < (race.source.samplingSeconds ?? 5)
      ? 'Viento estimado hacia arriba' : 'Último viento estimado hacia arriba';
  } else if (finite(demoAxis)) {
    orientation = 'Eje de viento ilustrativo hacia arriba';
  }
  const selected = race.boats.filter(b => state.selected.includes(b.id));
  const currentMarks = controlsAt(race,state.time);
  const legMatch = p => matchesLeg(p, state.leg);
  const filtered = selected.flatMap(b => b.points).filter(legMatch);
  const all = filtered.length ? filtered : race.boats.flatMap(b => b.points);
  let minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity;
  for (const p of [...all, ...currentMarks, ...currentMarks.flatMap(mark => mark.endpoints ?? [])]) {
    const x = rotateX(p), y = rotateY(p);
    minX = Math.min(minX, x); maxX = Math.max(maxX, x);
    minY = Math.min(minY, y); maxY = Math.max(maxY, y);
  }
  const scale = Math.min(680/Math.max(100,maxX-minX),400/Math.max(100,maxY-minY)) * (miniature ? 1 : state.zoom);
  const project = p => [width/2 + (rotateX(p)-(minX+maxX)/2)*scale, height/2 - (rotateY(p)-(minY+maxY)/2)*scale];
  const xy = p => project(p).map(n=>n.toFixed(1)).join(',');
  const eligible = boat => boat.points.filter(legMatch);
  const path = points => {
    let previous;
    return points.map(p => { const move = !previous || p.t-previous.t>Math.max(10,race.source.samplingSeconds??5) || p.breakBefore || p.segmentId !== previous.segmentId; previous=p; return `${move?'M':'L'}${xy(p)}`; }).join(' ');
  };
  const lineParts = selected.map(boat => {
    const pts = eligible(boat), active = boat.id === state.boatId;
    const ghost = `<path d="${path(pts)}" fill="none" stroke="${boat.color}" opacity="${active?.38:.25}" stroke-width="1.8" stroke-dasharray="3 5"/>`;
    const past = pts.filter(p=>p.t<=state.time);
    if (active && state.colorMode === 'gain') {
      return ghost + past.slice(1).map((p,i) => {
        const prev=past[i]; if(p.t-prev.t>Math.max(10,race.source.samplingSeconds??5) || p.breakBefore || p.segmentId !== prev.segmentId)return '';
        const gain=prev.gainM;
        const color = !finite(gain) ? '#99aeb2' : gain>4 ? '#208e70' : gain< -4 ? '#d87e71' : '#b5b99c';
        return `<path d="M${xy(prev)}L${xy(p)}" fill="none" stroke="${color}" stroke-width="3.2" stroke-linecap="round"/>`;
      }).join('');
    }
    return ghost + `<path d="${path(past)}" fill="none" stroke="${boat.color}" opacity="${active?1:.6}" stroke-width="${active?3:1.8}" stroke-linecap="round" stroke-linejoin="round"/>`;
  }).join('');
  const marks = currentMarks.map(mark => {
    const [x,y]=project(mark);
    const label=mark.type==='start'?'LARGADA':mark.type==='finish'?'LLEGADA':`BOYA ${mark.label}`;
    const color=mark.type==='start'?'#137a69':mark.type==='finish'?'#c27870':'#b58128';
    const line=mark.endpoints?.length===2?`<path d="M${xy(mark.endpoints[0])}L${xy(mark.endpoints[1])}" stroke="${color}" stroke-width="2" stroke-dasharray="5 4"/>`:'';
    return `<g class="map-control" data-control="${h(mark.id??mark.label)}"><title>${h(label)} · posición del control en este instante</title>${line}<g transform="translate(${x},${y})"><circle r="10" fill="#f8fbf9" stroke="${color}"/><circle r="4" fill="${color}"/><text x="16" y="4" font-size="11" fill="#536b72" paint-order="stroke" stroke="#edf5f5" stroke-width="3" font-family="Arial">${h(label)}</text></g></g>`;
  }).join('');
  const boats = race.boats.map(boat => {
    const point = sampleAt(boat,state.time);
    if (!point || !legMatch(point) || (!state.showFleet&&!state.selected.includes(boat.id))) return '';
    const [x,y]=project(point), active=boat.id===state.boatId, selected=state.selected.includes(boat.id);
    const symbol = finite(point.courseDeg) ? `<path d="M0-9 5 6 0 4-5 6Z" transform="rotate(${point.courseDeg - bearing})" fill="${selected?boat.color:'#9aafb3'}" stroke="white" stroke-width="1.3"/>` : `<circle r="4" fill="${selected?boat.color:'#9aafb3'}" stroke="white" stroke-width="1.3"/>`;
    return `<g class="map-boat" data-boat="${h(boat.id)}" transform="translate(${x},${y})" role="button" tabindex="0" aria-label="Seleccionar ${h(boat.name)}"><title>${h(boat.name)} · ${number(point.speedKnots)} kn</title>${active?'<circle r="18" fill="#137a69" opacity=".09"/><circle r="11" fill="white" opacity=".8"/>':''}${symbol}${active?`<rect x="14" y="-16" width="86" height="26" rx="6" fill="#fff" stroke="#dee6e3"/><text x="24" y="1" fill="#203c41" font-size="11" font-weight="600" font-family="Arial">${h(boat.sail||boat.name.slice(0,12))}</text>`:''}</g>`;
  }).join('');
  const id = miniature ? `grid-${race.id.replace(/[^a-z0-9]/gi,'')}` : 'grid-main';
  const compass = `<g class="map-north" transform="translate(858 53)" fill="#718c93"><title>Norte geográfico</title><text x="${(-19*sin).toFixed(1)}" y="${(-19*cos).toFixed(1)}" text-anchor="middle" dominant-baseline="central" font-family="Arial" font-size="10" font-weight="700">N</text><path d="M0-9 5 8 0 4-5 8Z" transform="rotate(${-bearing})"/><circle r="27" fill="none" stroke="#c8dada"/></g>`;
  return `<svg class="course-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Recorrido de ${h(race.name)}. Posiciones a ${clock(state.time)}. ${orientation}.">
  <defs><pattern id="${id}" width="46" height="46" patternUnits="userSpaceOnUse"><path d="M46 0H0V46" fill="none" stroke="#b9d1d5" stroke-width=".6" opacity=".42"/></pattern></defs>
  <rect width="920" height="540" fill="#edf5f5"/><rect width="920" height="540" fill="url(#${id})"/>
  ${race.source.kind==='demo'?'<g fill="none" stroke="#d2e4e2" stroke-width="1" opacity=".65"><path d="M-80 260C-30 150 70 170 120 60S160-20 180-30"/><path d="M-80 290C-20 170 90 180 140 60S180-20 200-30"/><path d="M-80 320C0 190 115 190 165 60S205-20 225-30"/><path d="M730 600c-10-95 160-100 180-190s30-105 90-120"/><path d="M750 610c-10-95 160-100 180-190s30-105 90-120"/><path d="M770 620c-10-95 160-100 180-190s30-105 90-120"/></g>':''}
  ${lineParts}${marks}${boats}
  ${!miniature?`${compass}<text x="818" y="57" text-anchor="end" font-family="Arial" font-size="11" fill="#607d84">${orientation}${race.source.kind==='demo'?' · Demo':''}</text><g transform="translate(28 507)"><path d="M0-4v4h${100*scale}v-4" fill="none" stroke="#81999f"/><text x="0" y="-10" font-family="Arial" font-size="10" fill="#81999f">100 m</text></g>`:''}
  </svg>`;
}

export function chartSvg(race, selectedIds, time, metric = 'speed', leg = 'all') {
  const width=900,height=132,left=34,right=14,top=13,bottom=26;
  const boats=race.boats.filter(b=>selectedIds.includes(b.id));
  const key=metric==='speed'?'speedKnots':'gainM';
  const visible=boats.flatMap(b=>b.points.filter(p=>matchesLeg(p,leg)));
  const values=visible.map(p=>p[key]).filter(finite);
  if (!values.length) return `<div class="chart-empty">${metric==='gain'?'Todavía no hay ganancias calculadas para esta regata.':'No hay velocidades disponibles en este tramo.'}</div>`;
  const low=metric==='speed'?0:values.reduce((min,v)=>Math.min(min,v),-10),high=values.reduce((max,v)=>Math.max(max,v),metric==='speed'?8:10)*1.1;
  const start=visible.reduce((v,p)=>Math.min(v,p.t),Infinity),end=visible.reduce((v,p)=>Math.max(v,p.t),0);
  const px=t=>left+((t-start)/Math.max(end-start,1))*(width-left-right),py=v=>top+(high-v)/(high-low)*(height-top-bottom);
  const grids=[0,1,2].map(i=>{const v=low+(high-low)*i/2,y=py(v);return `<path d="M${left} ${y}H${width-right}" stroke="#e9edec" stroke-dasharray="3 4"/><text x="22" y="${y+3}" text-anchor="end" fill="#9aa8ae" font-size="9">${Math.round(v)}</text>`;}).join('');
  const paths=boats.map(boat=>{ let prev;
    const d=boat.points.map(p=>{if(!finite(p[key])||!matchesLeg(p,leg)){prev=null;return '';}
      const cmd=!prev||p.t-prev.t>Math.max(10,race.source.samplingSeconds??5)||p.breakBefore||p.segmentId!==prev.segmentId?'M':'L';prev=p;return `${cmd}${px(p.t).toFixed(1)} ${py(p[key]).toFixed(1)}`;}).join(' ');
    return `<path d="${d}" fill="none" stroke="${boat.color}" stroke-width="1.8" stroke-linejoin="round" opacity=".85"/>`;
  }).join('');
  const ticks=[0,1,2,3,4].map(i=>{const t=start+(end-start)*i/4;return `<text x="${px(t)}" y="126" fill="#95a3a9" font-size="9" text-anchor="middle">${clock(t)}</text>`;}).join('');
  return `<svg class="chart-svg" data-chart="true" data-start="${start}" data-end="${end}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${metric==='speed'?'Velocidad en nudos':`Ganancia a ${gainHorizon(race)} segundos en metros`} a lo largo de la sesión. Usá la línea de tiempo para elegir un instante.">${grids}${paths}<path d="M${px(time)} ${top-3}V${height-bottom}" stroke="#1b6357" stroke-width="1"/><circle cx="${px(time)}" cy="${top-3}" r="3" fill="#1b6357"/>${ticks}</svg>`;
}
