import { mountManeuvers, draftReview } from './maneuver-ui.js';
import { legSummaryHtml } from './leg-summary-view.js';
import { legReplayTime, legSummaryCsv } from './leg-summary.js';
import { demoSession } from './demo.js';
import { escapeHtml as h, finite, number, signed, clock, sampleAt, mean, findMoments, matchesLeg, validateSession, csvSummary, windAt, isBackend, gainHorizon, isGpsOnly } from './domain.js';
import { groupCatalog, previewSvg, statusLabel } from './catalog.js';
import { icon } from './icons.js';
import { mapSvg, chartSvg } from './visuals.js';
import { segmentAssessment } from './predictions.js';
import { predictorStatusHtml } from './predictor-status.js';
import { loadConnectedSession, loadCatalog, loadCatalogRace } from './session.js';

let raceLoadAttempt=0;
const state = { reviewRange:null, legReference:null, catalog:null, pendingRace:null, eventFilter:'all', statusFilter:'all', libraryError:'', races:[], raceId:null, boatId:null, selected:[], time:0, playing:false, speed:8, view:'analysis', leg:'all', colorMode:'boat', chartMetric:'speed', zoom:1, showFleet:true, boatSearch:'', raceSearch:'' };
const $ = selector => document.querySelector(selector);
const race = () => state.races.find(r=>r.id===state.raceId);
const boat = () => race().boats.find(b=>b.id===state.boatId);
const current = () => sampleAt(boat(),state.time);
const analysisIssue = r => state.catalog?.races.find(e=>e.id===r.id)?.reason || '';
const pendingExplanation = r => analysisIssue(r)==='Sin geometría y observaciones para la ceñida declarada' ? 'No hay posiciones utilizables de los controles para iniciar el cálculo en la primera ceñida.' : analysisIssue(r) || 'Falta confirmar una ceñida de referencia para esta regata.';

const dateLabel = date => { const d=new Date(`${date}T12:00:00Z`); return Number.isNaN(d.getTime()) ? 'Fecha no informada' : new Intl.DateTimeFormat('es-AR',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(d); };
const btn = (action, name, label, extra='') => `<button class="icon-button" data-action="${action}" aria-label="${label}" title="${label}" ${extra}>${icon(name)}</button>`;

function shell() {
  $('#app').innerHTML = `<aside class="rail" aria-label="Navegación principal">
    <button class="brand-mark" data-action="analysis" aria-label="Sail-Data, ir al análisis">${icon('sail',30)}</button>
    <span class="rail-divider"></span>
    <nav><button class="rail-button" data-action="library" aria-label="Mis regatas" title="Mis regatas">${icon('grid')}<span>Regatas</span></button><button class="rail-button" data-action="analysis" aria-label="Analizar regata" title="Analizar regata">${icon('map')}<span>Analizar</span></button><button class="rail-button" data-action="compare" aria-label="Comparar barcos" title="Comparar barcos">${icon('compare')}<span>Comparar</span></button></nav>
    <div class="rail-bottom"><button class="rail-button" data-action="help" aria-label="Cómo usar Sail-Data" title="Cómo usar Sail-Data">${icon('info')}</button><div class="avatar" title="Espacio local">SD</div></div>
  </aside>
  <aside class="sidebar" id="sidebar" aria-label="Regata y barcos"><div class="sidebar-brand">sail<span>data</span><span class="beta-label">POC</span></div><div id="race-switch"></div><div class="sidebar-section-label">EN ESTA REGATA <span id="fleet-count"></span></div><label class="search-field">${icon('search',16)}<input id="boat-search" placeholder="Buscar barco o navegante" aria-label="Buscar barco o navegante" autocomplete="off" /></label><div class="boat-list" id="boat-list"></div><div class="selection-hint">${icon('compare',15)}<span>Seleccioná hasta 3 barcos para comparar.</span></div><div class="sidebar-bottom"><div class="source-dot"></div><div id="sidebar-source"></div><button class="icon-button" data-action="source" aria-label="Ver procedencia de los datos">${icon('info',16)}</button></div></aside>
  <div class="workspace"><header class="topbar"><div class="breadcrumb">${btn('sidebar','menu','Mostrar selección de barcos','data-mobile="true"')}<span>Espacio de análisis</span>${icon('chevron',13)}<strong id="breadcrumb-current">Regata 04</strong></div><div class="topbar-actions"><button class="demo-pill" id="source-pill" data-action="source"></button><button class="button button-small" data-action="import">${icon('upload',16)}<span>Cargar regata</span></button></div></header><main id="main" tabindex="-1"></main><footer class="workspace-footer"><span>Sail-Data <span class="footer-dot">·</span> Del recorrido a la decisión.</span><span>Análisis posterior a la regata</span></footer></div>`;
  $('#boat-search').addEventListener('input', event=>{state.boatSearch=event.target.value;renderBoats();});
  render();
}

function setView(view) { raceLoadAttempt++;state.pendingRace=null;state.view=race()?view:'library'; state.playing=false; document.body.classList.remove('sidebar-open'); render(); window.scrollTo(0,0); }
function render() {
  const r=race();
  $('#sidebar').hidden=!r;
  document.querySelectorAll('[data-action="analysis"],[data-action="compare"],[data-action="sidebar"],[data-action="source"]').forEach(b=>{b.disabled=!r;});
  document.querySelectorAll('.rail-button[data-action]').forEach(b=>{ const active=b.dataset.action===state.view; b.classList.toggle('active',active); if(active)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current'); });
  if(!r){
    $('#breadcrumb-current').textContent='Mis regatas';
    $('#source-pill').textContent='Biblioteca local';
    renderLibrary();return;
  }
  $('#race-switch').innerHTML=`<div class="eyebrow">REGATAS · ${state.catalog?.activeRaceCount??state.races.length} DISPONIBLES</div><button class="race-select" data-action="library" aria-label="Cambiar regata"><span class="race-symbol">${icon('flag',18)}</span><span><strong>${h(r.name)}</strong><small>${h(r.className)} · ${dateLabel(r.date)}</small></span>${icon('down',16)}</button>`;
  $('#fleet-count').textContent=r.boats.length;
  $('#breadcrumb-current').textContent=state.view==='library'?'Mis regatas':r.name;
  $('#source-pill').innerHTML=`<span class="status-dot"></span>${r.source.kind==='demo'?'Demo interactiva':'Datos reales'}`;
  $('#sidebar-source').innerHTML=`<strong>${r.source.kind==='demo'?'Datos de demostración':'Telemetría real'}</strong><small>${r.source.kind==='demo'?'Escenario y valores simulados':'Procesamiento local · retrospectivo'}</small>`;
  renderBoats();
  if(state.view==='library') {renderLibrary();return;}
  $('#main').innerHTML=`<section class="page-heading"><div><div class="eyebrow"><span class="tiny-line"></span> ${h(r.event)}</div><h1>${h(r.name)}<span class="title-divider">/</span><span class="title-class">${h(r.className)}</span></h1><div class="page-meta"><span>${icon('pin',14)}${h(r.location)}</span><span>${icon('clock',14)}${clock(r.duration)} de registro GPS</span><span>${icon('sail',14)}${r.boats.length} barcos${isBackend(r)?` con GPS · ${r.source.fleetSize} en la flota`:''}</span></div></div><button class="button" data-action="export" ${state.view==='maneuvers'?'hidden':''}>${icon('download',16)}<span>Exportar resumen</span></button></section>
  <div class="view-bar"><div class="view-tabs" role="tablist" aria-label="Vista de análisis"><button role="tab" aria-selected="${state.view==='analysis'}" data-action="analysis" class="${state.view==='analysis'?'active':''}">${icon('map',16)}Recorrido</button><button role="tab" aria-selected="${state.view==='compare'}" data-action="compare" class="${state.view==='compare'?'active':''}">${icon('compare',16)}Comparación</button><button role="tab" aria-selected="${state.view==='legs'}" data-action="legs" class="${state.view==='legs'?'active':''}">${icon('flag',16)}Resumen por pierna</button><button role="tab" aria-selected="${state.view==='maneuvers'}" data-action="maneuvers" class="${state.view==='maneuvers'?'active':''}">${icon('compare',16)}Maniobras</button><button role="tab" aria-selected="${state.view==='quality'}" data-action="quality" class="${state.view==='quality'?'active':''}">${icon('shield',16)}Calidad de datos</button></div><button class="view-note text-button" data-action="chart" ${['legs','maneuvers'].includes(state.view)?'hidden':''}>${icon('chart',14)} Ver gráfico</button></div>
  ${isGpsOnly(r)?`<div class="gps-status-note" role="note"><strong>GPS y piernas disponibles.</strong> ${analysisIssue(r)?h(pendingExplanation(r)):'Los puestos, las ganancias y el viento quedan pendientes de confirmar una ceñida de referencia para esta regata.'}</div>`:''}<div class="metrics-row" id="metrics"></div>
  ${r.predictions&&state.view==='analysis'?'<section class="segment-assessment" id="segment-assessment" aria-label="Evaluación del tramo"></section>':''}
  <div id="view-content"></div>
  <section class="timeline-card timeline-overview" aria-label="Controles de reproducción"><div class="timeline-top"><div class="play-buttons">${btn('restart','back','Volver al inicio')}<button class="play-button" data-action="play" id="play-button" aria-label="Reproducir">${icon('play',19)}</button><button class="speed-button" data-action="speed" aria-label="Cambiar velocidad de reproducción">${state.speed}×</button></div><div class="time-display"><strong id="time-current">${clock(state.time)}</strong><span>/ <span id="time-end">${clock(r.duration)}</span></span></div><div id="leg-indicator" class="leg-indicator"></div><span class="keyboard-hint"><kbd>espacio</kbd> para reproducir</span></div><label class="sr-only" for="timeline">Tiempo de la sesión, en segundos</label><input id="timeline" class="timeline" type="range" min="0" max="${r.duration}" step="1" value="${state.time}"/><div class="timeline-labels"><span id="range-start">00:00</span><span id="session-clock">Tiempo de registro GPS</span><span id="range-end">${clock(r.duration)}</span></div></section>
  <section class="chart-card" id="chart-section" tabindex="-1"><div class="chart-header"><div><h2>Evolución durante la sesión</h2><div class="chart-legend" id="chart-legend"></div></div><div class="segmented"><button data-metric="speed" class="${state.chartMetric==='speed'?'active':''}" aria-pressed="${state.chartMetric==='speed'}">Velocidad <span>kn</span></button><button data-metric="gain" ${isGpsOnly(r)?'disabled title="Ganancias todavía no calculadas"':''} class="${state.chartMetric==='gain'?'active':''}" aria-pressed="${state.chartMetric==='gain'}">Ganancia <span>m</span></button></div></div><div id="speed-chart"></div></section>`;
  $('#view-content').before($('.timeline-card'));
  if(state.view==='analysis')renderAnalysis();
  if(state.view==='compare')renderComparison();
  if(state.view==='quality')renderQuality();
  if(state.view==='legs')renderLegSummary();
  if(state.view==='maneuvers')mountManeuvers($('#view-content'),{race:r,selected:[...state.selected],focused:state.boatId,time:state.time,generation:state.catalog?.generation,onReplay:openReviewedRange});
  for(const element of [$('#metrics'),$('.timeline-card'),$('#chart-section'),$('.gps-status-note')].filter(Boolean)) element.hidden=['legs','maneuvers'].includes(state.view);
  $('#timeline').addEventListener('input',event=>{state.playing=false;setTime(Number(event.target.value));});
  updateTimeBounds();updateDynamic();
}

function renderBoats() {
  const needle=state.boatSearch.toLocaleLowerCase();
  const visible=race().boats.filter(b=>`${b.name} ${b.sail}`.toLocaleLowerCase().includes(needle));
  $('#boat-list').innerHTML=visible.length?visible.map(b=>`<div class="boat-row ${b.id===state.boatId?'focused':''}"><button class="boat-main" data-boat="${h(b.id)}" title="${h(b.name)} · ${h(b.sail)}" aria-pressed="${b.id===state.boatId}"><span class="boat-icon" style="--boat-color:${b.color}">${icon('sail',18)}</span><span class="boat-text"><strong>${h(b.name)}</strong><small>${h(b.sail||'Sin número de vela')}</small></span></button><div class="boat-extra"><span class="boat-speed" data-speed-for="${h(b.id)}">${number(sampleAt(b,state.time)?.speedKnots)}</span><label class="compare-check" style="--boat-color:${b.color}"><input type="checkbox" data-select="${h(b.id)}" ${state.selected.includes(b.id)?'checked':''} aria-label="Comparar ${h(b.name)}"/><span>${icon('check',10)}</span></label></div></div>`).join(''):'<div class="empty-list">No encontramos ese barco.</div>';
}

function renderAnalysis() {
  const r=race(), b=boat();
  const legs=[...new Set(b.points.map(p=>p.leg).filter(finite))].sort((a,b)=>a-b);
  const legLabel=state.leg==='all'?'Todo el GPS':state.leg==='confirmed'?'Piernas confirmadas':`Pierna ${Number(state.leg)+1}`;
  $('#view-content').innerHTML=`<div class="review-replay-actions"><button class="button" data-action="review-note">Marcar para revisar</button>${state.reviewRange?`<span>Intervalo ${clock(state.reviewRange.start)}–${clock(state.reviewRange.end)}</span><button class="text-button" data-action="clear-review">Ver recorrido completo</button>`:''}</div><div class="analysis-grid"><section class="map-card" id="map-card"><div class="map-toolbar"><div class="leg-tabs" role="group" aria-label="Filtrar por pierna">${legs.length?`<button data-leg="confirmed" class="${state.leg==='confirmed'?'active':''}" aria-pressed="${state.leg==='confirmed'}">Piernas confirmadas</button>`:''}<button data-leg="all" class="${state.leg==='all'?'active':''}" aria-pressed="${state.leg==='all'}">Todo el GPS</button>${legs.map(l=>`<button data-leg="${l}" class="${state.leg===String(l)?'active':''}" aria-pressed="${state.leg===String(l)}">P${l+1}</button>`).join('')}</div>${btn('fit','expand','Ajustar recorrido a la vista')}</div><div class="map-area"><div id="course-map"></div><div class="map-floating"><span class="live-dot"></span><span id="map-focused-boat"></span><span class="floating-divider"></span><span id="map-boat-speed"></span></div><div class="zoom-control">${btn('zoom-in','plus','Acercar recorrido')}${btn('zoom-out','minus','Alejar recorrido')}</div></div><div class="map-bottom"><div class="map-legend">${state.colorMode==='gain'&&boat().points.some(p=>finite(p.gainM))?`<span>Ganancia · últimos ${gainHorizon(r)} s</span><i class="legend-gradient"></i><span>Pierde</span><span>Gana</span>`:'<span>Por barco · punteado: recorrido completo</span>'}</div><label class="fleet-toggle"><input id="fleet-toggle" type="checkbox" ${state.showFleet?'checked':''}/><span>Ver flota</span></label><button class="text-button" data-action="color">${icon('layers',15)}<span id="color-mode">${state.colorMode==='gain'?'Por ganancia':'Por barco'}</span></button></div></section>
  <aside class="inspector"><section class="moments-card"><div class="section-heading"><div><span class="eyebrow">EL DEBRIEF</span><h2>Momentos clave</h2></div>${icon('chart',20)}</div><p class="card-description" id="debrief-scope">${h(b.sail||b.name)} · ${legLabel}</p><div id="moments-list"></div><div class="moments-footer">Seleccioná un momento. Los giros GPS son candidatos, no maniobras confirmadas.</div></section><section class="wind-card" id="wind-card"></section></aside></div>`;
  $('#fleet-toggle').addEventListener('change',event=>{state.showFleet=event.target.checked;updateMap();});
  renderMoments();
}

function renderMoments() {
  const moments=findMoments(boat(),state.leg);
  $('#moments-list').innerHTML=moments.length?moments.slice(0,4).map(m=>`<button class="moment ${m.type}" data-time="${m.t}"><span class="moment-icon">${icon(m.type,18)}</span><span class="moment-text"><strong>${m.title}</strong><small>${clock(m.t)} ${finite(m.leg)?`· Pierna ${m.leg+1}`:''}</small></span><span class="moment-value">${m.type==='turn'?(finite(m.turnAngleDeg)?`${number(m.turnAngleDeg,0)}<small>°</small>`:icon('chevron',16)):`${signed(m.gainM)}<small>m</small>`}</span></button>`).join(''):`<div class="empty-moments">${icon('flag',24)}<strong>Sin momentos en esta selección</strong><p>Podés explorar el GPS y la velocidad.</p></div>`;
  $('.moments-footer').hidden=!moments.length;
}

function renderComparison() {
  $('#view-content').innerHTML=`<section class="comparison-card"><div class="comparison-intro"><div><span class="eyebrow">LADO A LADO</span><h2>Distintos recorridos. El mismo instante.</h2><p>Compará hasta tres barcos seleccionándolos en la flota.</p></div><span class="subtle-badge">${state.selected.length} / 3 barcos</span></div><div id="comparison-grid" class="comparison-grid"></div><div class="comparison-note">${icon('info',16)} Las diferencias observadas describen el recorrido. No prueban el efecto de una decisión táctica.</div></section>`;
}

function renderLegSummary() {
  if(!state.selected.includes(state.legReference))state.legReference=state.selected.includes(state.boatId)?state.boatId:state.selected[0];
  $('#view-content').innerHTML=legSummaryHtml(race(),state.selected,state.legReference);
  $('#leg-reference')?.addEventListener('change',event=>{
    const open=[...document.querySelectorAll('[data-summary-leg][open]')].map(el=>el.dataset.summaryLeg);
    state.legReference=event.target.value;renderLegSummary();
    document.querySelectorAll('[data-summary-leg]').forEach(el=>{el.open=open.includes(el.dataset.summaryLeg);});
  });
}

function renderQuality() {
  const b=boat(),r=race(),valid=b.points.filter(p=>finite(p.speedKnots)).length;
  const repaired=b.points.filter(p=>p.quality.includes('interpolated')||p.quality.includes('recomputed')).length;
  $('#view-content').innerHTML=`<section class="quality-card"><div><span class="eyebrow">DATOS CON CONTEXTO</span><h2>Conocé lo que estás mirando.</h2><p>Disponibilidad y procedencia de las observaciones de ${h(b.name)}.</p></div><div class="quality-grid"><div><span>Posiciones cargadas</span><strong>${b.points.length.toLocaleString('es-AR')}</strong></div><div><span>Velocidad disponible</span><strong>${number(100*valid/b.points.length,0)}<small>%</small></strong></div><div><span>Posiciones reconstruidas*</span><strong>${repaired}</strong></div></div><div class="quality-details"><div><span>Fuente</span><strong>${h(r.source.label)}</strong></div><div><span>Tipo de análisis</span><strong>${r.source.kind==='demo'?'Demostración sintética':'Retrospectivo'}</strong></div><div><span>Ganancia relativa</span><strong>${b.points.some(p=>finite(p.gainM))?(r.source.kind==='demo'?'Ilustrativa · no es un resultado real':isBackend(r)?'Rivales fijos · últimos 30 s':'Acercamiento relativo · últimos 60 s'):'Pendiente de cálculo'}</strong></div><div><span>Viento</span><strong>${r.source.kind==='demo'?'Eje ilustrativo · dirección no validada':isGpsOnly(r)?h(pendingExplanation(r)):isBackend(r)?'INS para puestos · AVG para tipos de pierna':r.windEstimates.some(w=>finite(w.axisDeg))?'Eje GPS experimental · sentido sin validar':'Sin señal suficiente para un eje GPS'}</strong></div><div><span>Predicción táctica</span><strong>No disponible</strong></div></div><p class="footnote">* Según las marcas de calidad del archivo. Una observación conservada no garantiza que esté validada. Los huecos y los cambios de segmento se interrumpen en el recorrido. Muestreo para pantalla: ${r.source.samplingSeconds??5} s. Los conteos y estadísticas corresponden a las muestras cargadas para visualizar.</p></section>`;
}

function renderLibrary() {
  if(state.catalog){renderCatalogLibrary();return;}
  $('#main').innerHTML=`<section class="page-heading library-heading"><div><div class="eyebrow"><span class="tiny-line"></span> TU ESPACIO EN EL AGUA</div><h1>Cada regata tiene algo que contar.</h1><p>${race().source.kind==='local'?`${state.races.length} regatas preparadas${race().source.datasetRaceCount?` de un histórico de ${race().source.datasetRaceCount}`:''}. El resto todavía no está cargado en esta POC.`:'Elegí una sesión de demostración.'}</p></div><button class="button button-primary" data-action="import">${icon('plus',17)}Cargar regata</button></section><div class="library-bar"><h2>Mis regatas <span class="count-badge">${state.races.length}</span></h2><label class="search-field library-search">${icon('search',17)}<input id="race-search" aria-label="Buscar regatas" placeholder="Buscar por regata, evento o clase" value="${h(state.raceSearch)}"/></label></div><div id="race-cards" class="race-cards"></div><div class="library-callout"><span class="callout-icon">${icon('sail',28)}</span><div><h3>La próxima conversación empieza acá.</h3><p>Recorridos, velocidad y contexto, juntos para un debrief más claro.</p></div><button class="text-button" data-action="help">Conocer el espacio ${icon('arrow',18)}</button></div>`;
  $('#race-search').addEventListener('input',e=>{state.raceSearch=e.target.value;renderRaceCards();});renderRaceCards();
}

function renderRaceCards() {
  if(state.catalog){renderCatalogCards();return;}
  const filtered=state.races.filter(r=>`${r.name} ${r.event} ${r.className}`.toLocaleLowerCase().includes(state.raceSearch.toLocaleLowerCase()));
  $('#race-cards').innerHTML=filtered.length?filtered.map(r=>`<article class="race-card"><div class="race-thumbnail">${mapSvg(r,{...state,time:r.duration,selected:r.boats.slice(0,3).map(b=>b.id),boatId:r.boats[0].id,leg:'all',showFleet:false,zoom:1},true)}<span class="thumbnail-badge">${r.source.kind==='demo'?'DEMOSTRACIÓN':'DATOS REALES'}</span></div><div class="race-card-body"><span class="eyebrow">${dateLabel(r.date)} · ${h(r.className)}</span><h3>${h(r.name)}</h3><p>${h(r.event)}</p><div class="race-card-meta"><span>${icon('sail',15)}${r.boats.length} barcos</span><span>${icon('clock',15)}${clock(r.duration)}</span></div><button class="open-race" data-race="${h(r.id)}">Abrir análisis ${icon('arrow',17)}</button></div></article>`).join(''):'<div class="library-empty">No hay regatas que coincidan con tu búsqueda.</div>';
}

function renderCatalogLibrary() {
  const catalog=state.catalog, events=[...new Map(catalog.races.map(r=>[r.eventId,r.event])).entries()];
  const analyzed=catalog.races.filter(r=>r.status==='analysis_ready').length;
  $('#main').innerHTML=`<section class="page-heading library-heading"><div><div class="eyebrow"><span class="tiny-line"></span> TU ESPACIO EN EL AGUA</div><h1>Elegí el campeonato. Volvé a la regata.</h1><p>${catalog.activeRaceCount} regatas activas · ${catalog.eventCount} campeonatos · ${analyzed} con puestos y ganancias. Se carga una regata a la vez.</p></div><button class="button" data-action="import">${icon('upload',17)}Importar sesión</button></section><div class="library-bar"><h2>Biblioteca <span class="count-badge">${catalog.activeRaceCount}</span></h2><label class="search-field library-search">${icon('search',17)}<input id="race-search" aria-label="Buscar regatas" placeholder="Regata, campeonato o fecha" value="${h(state.raceSearch)}"/></label></div><div class="catalog-filters"><label>Campeonato<select id="event-filter"><option value="all">Todos los campeonatos</option>${events.map(([id,name])=>`<option value="${h(id)}" ${state.eventFilter===id?'selected':''}>${h(name)} · ${h(catalog.races.find(r=>r.eventId===id).date.slice(0,4))}</option>`).join('')}</select></label><label>Datos disponibles<select id="status-filter">${[['all','Todos los estados'],['analysis_ready','Puestos y ganancias'],['gps_ready','Solo GPS'],['unavailable','No disponible']].map(([id,name])=>`<option value="${id}" ${state.statusFilter===id?'selected':''}>${name}</option>`).join('')}</select></label></div><p id="library-status" class="library-status" aria-live="polite"></p><div id="race-cards" class="catalog-groups"></div>`;
  $('#race-search').addEventListener('input',e=>{state.raceSearch=e.target.value;renderCatalogCards();});
  $('#event-filter').addEventListener('change',e=>{state.eventFilter=e.target.value;renderCatalogCards();});
  $('#status-filter').addEventListener('change',e=>{state.statusFilter=e.target.value;renderCatalogCards();});
  $('#library-status').insertAdjacentHTML('beforebegin',predictorStatusHtml(catalog));
  renderCatalogCards();
}
function renderCatalogCards() {
  const groups=groupCatalog(state.catalog,state.raceSearch,state.eventFilter,state.statusFilter);
  $('#library-status').textContent=state.libraryError || (state.pendingRace?'Cargando la regata seleccionada…':`${groups.reduce((n,g)=>n+g.races.length,0)} regatas en esta selección`);
  $('#race-cards').innerHTML=groups.length?groups.map(group=>`<section class="championship-group" data-event="${h(group.id)}"><div class="championship-heading"><h2>${h(group.name)}</h2><span>${group.races.length} regatas · ${h(group.races.at(-1).date)} — ${h(group.races[0].date)}</span></div><div class="race-cards">${group.races.map(r=>`<article class="race-card" data-catalog-status="${r.status}"><div class="race-thumbnail">${previewSvg(r)}<span class="thumbnail-badge ${r.status}">${statusLabel(r.status)}</span></div><div class="race-card-body"><span class="eyebrow">${dateLabel(r.date)} · ${h(r.className)}</span><h3>${h(r.name)}</h3><p>${r.status==='analysis_ready'?'Puestos por pierna, ganancias de 30 s y viento estimado.':r.status==='gps_ready'?(r.reason?h(r.reason):'Recorrido, velocidad GPS y piernas. Métricas tácticas pendientes.'):h(r.reason)}</p><div class="race-card-meta"><span>${icon('sail',15)}${r.boatCount} barcos con GPS</span><span>${icon('clock',15)}${finite(r.duration)?clock(r.duration):'—'}</span></div><button class="open-race" data-race="${h(r.id)}" ${r.status==='unavailable'||state.pendingRace===r.id?'disabled':''}>${state.pendingRace===r.id?'Cargando…':r.status==='analysis_ready'?'Abrir análisis':r.status==='gps_ready'?'Abrir GPS':'No disponible'} ${icon('arrow',17)}</button></div></article>`).join('')}</div></section>`).join(''):'<div class="library-empty">No hay regatas que coincidan con los filtros.</div>';
}

function openReviewedRange(interval) {
  if(!race().boats.some(b=>b.id===interval.boatId)){toast('Ese barco no tiene GPS visible en esta sesión.');return;}
  state.boatId=interval.boatId;if(!state.selected.includes(interval.boatId))state.selected=[interval.boatId,...state.selected].slice(0,3);
  state.reviewRange={boatId:interval.boatId,start:Math.max(0,Math.min(race().duration,interval.start)),end:Math.min(race().duration,interval.end)};
  state.leg='all';state.time=state.reviewRange.start;state.playing=false;state.view='analysis';render();
  $('#map-card').scrollIntoView({block:'start'});
}

function timeBounds() {
  if(state.reviewRange?.boatId===state.boatId)return [state.reviewRange.start,Math.max(state.reviewRange.start,state.reviewRange.end)];
  const pts=boat().points.filter(p=>matchesLeg(p,state.leg));
  return pts.length?[pts[0].t,pts.at(-1).t]:[0,race().duration];
}
function updateTimeBounds() {
  const [min,max]=timeBounds(),slider=$('#timeline');if(!slider)return;
  slider.min=min;slider.max=max;state.time=Math.min(max,Math.max(min,state.time));
  $('#range-start').textContent=clock(min);$('#range-end').textContent=clock(max);$('#time-end').textContent=clock(max);
}
function setTime(time) {const [min,max]=timeBounds();state.time=Math.min(max,Math.max(min,time));updateDynamic();}
function updateMap() { if($('#course-map'))$('#course-map').innerHTML=mapSvg(race(),state); }

function renderWind(r,p) {
  if(isGpsOnly(r)){
    $('#wind-card').innerHTML=`<div class="wind-card-heading">${icon('wind',18)}<strong>Viento pendiente</strong></div><p>${h(pendingExplanation(r))} Todavía no se calculan viento, puestos ni ganancias.</p>`;
    return;
  }
  if (isBackend(r)) {
    const w=windAt(r,state.time,p?.leg), labels={estimated_tack_bisector:'Bisectriz nueva',held_previous:'Valor conservado',course_axis:'Eje provisional',unavailable:'Sin referencia'};
    $('#wind-card').innerHTML=`<div class="wind-card-heading">${icon('wind',18)}<strong>Viento estimado</strong><span class="subtle-badge">${h(labels[w?.source]??'Sin referencia')}</span></div><div class="wind-content"><div><strong>${number(w?.fromDeg,1)}°</strong><small>Desde · instantáneo para puestos</small><strong>${number(w?.avgFromDeg,1)}°</strong><small>Promedio acumulado para tipos de pierna</small></div></div><p>${w?.boatCount??0} barcos de apoyo nuevo · antigüedad ${number(w?.ageS == null ? null : w.ageS + state.time-w.t,0)} s</p><p class="wind-limitation">Estimación desde rumbos GPS. Sin medición instrumental de dirección o intensidad. Muestras cada ${r.source.samplingSeconds??5} s.${r.analysis?.reference?` Referencia inicial: pierna ${r.analysis.reference.leg_index+1} declarada de ceñida.`:''}</p>`;
    return;
  }
  const w=windAt(r,state.time,p?.leg),demo=r.source.kind==='demo'&&r.wind;
  const axis=demo?r.wind.axisDeg:w?.axisDeg;
  const available=finite(axis);
  $('#wind-card').innerHTML=`<div class="wind-card-heading">${icon('wind',18)}<strong>Viento · eje inferido</strong><span class="subtle-badge">${demo?'Demo':available?'Experimental':'Sin señal'}</span></div>${available?`<div class="wind-content"><div class="wind-compass"><span>N</span><div style="transform:rotate(${axis}deg)">↕</div></div><div><strong>${number(axis,0)}° <span>↔</span> ${number((axis+180)%360,0)}°</strong><small>${demo?'Eje ilustrativo':`${w.boatCount} barcos · últimos 120 s`}</small></div></div>${!demo?`<p>Dispersión de rumbos: ${number(w.spreadDeg,1)}°. No es un intervalo de confianza.</p>`:''}<p class="wind-limitation">Sentido e intensidad del viento sin validar. Los dos sentidos del eje son posibles.</p>`:`<p class="wind-unavailable">${h(w?.reason??(finite(p?.leg)?'No hay rumbos suficientes para este instante.':'Elegí un instante dentro de una pierna confirmada.'))}</p><p>La estimación se abstiene si no encuentra dos grupos de rumbos estables. No completa el viento con valores ficticios.</p>`}`;
}

function updateDynamic() {
  if(!race()||['library','legs','maneuvers'].includes(state.view))return;
  const r=race(),b=boat(),p=current();
  let metrics=[{label:'Velocidad actual',value:number(p?.speedKnots),unit:'kn',foot:'Sobre el fondo',icon:'chart'},{label:`Ganancia · últimos ${gainHorizon(r)} s`,value:signed(p?.gainM),unit:finite(p?.gainM)?'m':'',foot:finite(p?.gainM)?(r.source.kind==='demo'?'Valor ilustrativo':`${isBackend(r)?'Rivales fijos':'Frente a la mediana'} · ${p.gainPeers??'—'} ${isBackend(r)?'rivales':'barcos'}`):'Sin dato para esta ventana',icon:'gain',tone:finite(p?.gainM)?(p.gainM>=0?'positive':'negative'):''},{label:'Rumbo GPS',value:number(p?.courseDeg,0),unit:finite(p?.courseDeg)?'°':'',foot:'Respecto del norte',icon:'wind'},{label:'Pierna actual',value:finite(p?.leg)?String(p.leg+1).padStart(2,'0'):'—',unit:'',foot:finite(p?.leg)?'Dentro del recorrido':'Fuera de piernas confirmadas',icon:'flag'}];
  if (isBackend(r)) {
    const kind={upwind:'Ceñida',reach:'Reach',downwind:'Popa'}[p?.legType];
    metrics = [
      {label:'Puesto en la pierna',value:number(p?.legRank,0),unit:finite(p?.legRank)?`/ ${p.rankComparedBoats}`:'',foot:finite(p?.legRank)?`Pierna ${p.leg+1} · ${kind??'Tipo sin dato'} · muestra ${clock(p.t)}`:'Sin posición comparable',icon:'flag'},
      metrics[1],
      {label:'Puestos · últimos 30 s',value:signed(p?.positionsGained),unit:'',foot:finite(p?.positionsGained)?`En el mismo grupo de ${p.gainPeers} rivales`:'Sin grupo completo en ambos instantes',icon:'compare',tone:finite(p?.positionsGained)?(p.positionsGained>=0?'positive':'negative'):''},
      metrics[0]
    ];
  }
  if(isGpsOnly(r)) metrics=[metrics[0],metrics[2],metrics[3],{label:'Puestos y ganancias',value:'Pendientes',unit:'',foot:analysisIssue(r)?'Faltan datos para completar el cálculo':'Falta confirmar una ceñida de referencia',icon:'flag'}];
  $('#metrics').innerHTML=metrics.map(m=>`<div class="metric"><div class="metric-label">${m.label}${icon(m.icon,16)}</div><div class="metric-value ${m.tone||''}">${m.value}<span>${m.unit}</span></div><div class="metric-foot">${m.foot}</div></div>`).join('');
  const assessment=$('#segment-assessment');
  if(assessment) renderSegmentAssessment(assessment,r,b);
  const utc=Date.parse(r.startUtc);$('#session-clock').textContent=Number.isFinite(utc)?`${new Date(utc+state.time*1000).toISOString().slice(11,19)} UTC · tiempo de sesión`:'Tiempo de sesión';
  $('#time-current').textContent=clock(state.time);$('#timeline').value=state.time;
  const [min,max]=timeBounds();$('#timeline').style.setProperty('--progress',`${100*(state.time-min)/Math.max(max-min,1)}%`);
  $('#timeline').setAttribute('aria-valuetext',clock(state.time));
  $('#play-button').innerHTML=icon(state.playing?'pause':'play',19);$('#play-button').setAttribute('aria-label',state.playing?'Pausar':'Reproducir');
  $('#leg-indicator').textContent=finite(p?.leg)?`Pierna ${p.leg+1}`:'Fuera de piernas confirmadas';
  $('#chart-legend').innerHTML=r.boats.filter(x=>state.selected.includes(x.id)).map(x=>`<span><i style="background:${x.color}"></i>${h(x.name)}</span>`).join('');
  $('#speed-chart').innerHTML=chartSvg(r,state.selected,state.time,state.chartMetric,state.leg);
  document.querySelectorAll('[data-speed-for]').forEach(el=>{const x=r.boats.find(a=>a.id===el.dataset.speedFor);el.textContent=number(sampleAt(x,state.time)?.speedKnots);});
  if(state.view==='analysis') {
    updateMap();$('#map-focused-boat').textContent=b.sail||b.name;$('#map-boat-speed').textContent=`${number(p?.speedKnots)} kn`;
    renderWind(r,p);
    document.querySelectorAll('.moment').forEach(el=>el.classList.toggle('current',Math.abs(Number(el.dataset.time)-state.time)<10));
  }
  if(state.view==='compare') {
    $('#comparison-grid').innerHTML=r.boats.filter(x=>state.selected.includes(x.id)).map(x=>{
      const s=sampleAt(x,state.time),speeds=x.points.filter(z=>matchesLeg(z,state.leg)).map(z=>z.speedKnots).filter(finite);
      return `<article class="comparison-boat" style="--boat-color:${x.color}"><div class="comparison-boat-header"><span class="boat-icon">${icon('sail',24)}</span><strong>${h(x.name)}</strong><small>${h(x.sail)}</small></div><div class="compare-main-value">${number(s?.speedKnots)}<span>kn ahora</span></div><dl>${isBackend(r)?`<div><dt>Puesto en la pierna ${finite(s?.leg)?s.leg+1:'—'}</dt><dd>${number(s?.legRank,0)} / ${number(s?.rankComparedBoats,0)}</dd></div><div><dt>Puestos en el grupo · 30 s</dt><dd>${signed(s?.positionsGained)}</dd></div>`:''}<div><dt>Media de muestras del tramo</dt><dd>${number(mean(speeds))} kn</dd></div><div><dt>Máxima de muestras del tramo</dt><dd>${number(speeds.length?Math.max(...speeds):null)} kn</dd></div><div><dt>Ganancia · últimos ${gainHorizon(r)} s</dt><dd class="${finite(s?.gainM)?(s.gainM>=0?'positive':'negative'):''}">${signed(s?.gainM)}${finite(s?.gainM)?' m':''}</dd></div><div><dt>Rumbo GPS</dt><dd>${number(s?.courseDeg,0)}${finite(s?.courseDeg)?'°':''}</dd></div><div><dt>Pierna</dt><dd>${finite(s?.leg)?s.leg+1:'Sin dato'}</dd></div></dl></article>`;
    }).join('')+(state.selected.length<3?`<div class="comparison-add">${icon('plus',26)}<strong>Sumá otro punto de vista</strong><p>Marcá otro barco en la lista de la izquierda.</p><button class="button" data-action="sidebar">Ver flota</button></div>`:'');
  }
}

function renderSegmentAssessment(section,race,boat) {
  const score=segmentAssessment(race.predictions,boat,state.time);
  const label='<strong>Evaluación del tramo · 30 s</strong>';
  if(!score) {
    section.removeAttribute('data-outcome');
    section.innerHTML=`${label}<span>Sin estimación para esta ventana. El modelo cubre la primera ceñida.</span>`;
    return;
  }
  const [outcome,category,symbol]=score.difference>0?['above','Por encima de lo esperado','gain']:
    score.difference<0?['below','Por debajo de lo esperado','loss']:['aligned','En línea con lo esperado','minus'];
  const change=`${score.difference>0?'+':''}${number(score.difference)} m`;
  const gainText=value=>number(Math.abs(value)<0.05?0:value);
  section.dataset.outcome=outcome;
  section.innerHTML=`${label}<span>${clock(score.start)}–${clock(score.end)}</span>
    <span class="segment-assessment-result">
      <strong class="segment-assessment-status">${icon(symbol,16)}${category}</strong>
      <strong>${change}</strong>
    </span>
    <span>Ganancia observada ${gainText(score.observed)} m · estimada ${gainText(score.expected)} m</span>`;
}

function selectBoat(id) {
  if(id!==state.boatId)state.reviewRange=null;
  if(!race().boats.some(b=>b.id===id))return;
  document.body.classList.remove('sidebar-open');
  state.boatId=id;if(!state.selected.includes(id))state.selected=[id,...state.selected].slice(0,3);
  if(state.leg!=='all'&&!boat().points.some(p=>matchesLeg(p,state.leg)))state.leg='all';
  state.playing=false;render();
}
function activateRace(id) {
  if(!state.races.some(r=>r.id===id))return;
  state.raceId=id;state.reviewRange=null;state.legReference=null;state.boatId=race().boats[0].id;state.selected=race().boats.slice(0,3).map(b=>b.id);state.time=Math.min(210,race().duration);state.leg=race().source.kind==='local'&&boat().points.some(p=>finite(p.leg))?'confirmed':'all';state.zoom=1;state.boatSearch='';state.chartMetric='speed';state.colorMode=boat().points.some(p=>finite(p.gainM))?'gain':'boat';state.playing=false;state.view='analysis';document.body.classList.remove('sidebar-open');shell();window.scrollTo(0,0);
}
async function openRace(id) {
  const attempt=++raceLoadAttempt;
  state.playing=false;state.libraryError='';
  if (!state.catalog || state.races.some(r=>r.id===id)) {state.pendingRace=null;activateRace(id);return;}
  state.pendingRace=id;renderRaceCards();
  try {
    const session=await loadCatalogRace(state.catalog,id);
    if(attempt!==raceLoadAttempt)return;
    state.races=session.races;state.pendingRace=null;activateRace(id);
  } catch(error){
    if(attempt!==raceLoadAttempt)return;
    state.pendingRace=null;state.libraryError=error.message;renderRaceCards();
  }
}
function useSession(session,catalog=null) {
  raceLoadAttempt++;state.pendingRace=null;state.catalog=catalog;state.libraryError='';state.raceSearch='';state.eventFilter='all';state.statusFilter='all';
  state.races=session?.races??[];state.raceId=null;state.boatId=null;state.selected=[];state.playing=false;
  if(session)activateRace(session.races[0].id);
  if(catalog){state.view='library';shell();}
}
let connectionAttempt=0;
async function connectSession() {
  const attempt=++connectionAttempt;
  raceLoadAttempt++;state.playing=false;state.races=[];state.catalog=null;state.raceId=null;
  $('#app').innerHTML=`<main id="main" class="connection-screen" aria-live="polite"><span class="eyebrow">SAIL-DATA</span><h1>Abriendo tus regatas.</h1><p>Cargando el catálogo local…</p></main>`;
  try {
    const catalog=await loadCatalog();
    const session=catalog?(catalog.defaultRaceId?await loadCatalogRace(catalog,catalog.defaultRaceId):null):await loadConnectedSession();
    if(attempt===connectionAttempt)useSession(session,catalog);
  } catch(error) {if(attempt!==connectionAttempt)return;$('#app').innerHTML=`<main id="main" class="connection-screen"><span class="eyebrow">SAIL-DATA</span><h1>Conectemos tus regatas.</h1><p role="alert">${h(error.message)}</p><p>También podés cargar un archivo de sesión JSON ya preparado.</p><div class="connection-actions"><button class="button button-primary" data-action="retry">Volver a intentar</button><button class="button" data-action="import">Cargar archivo JSON</button><button class="text-button" data-action="demo">Explorar demo sintética</button></div></main>`;}
}
let toastTimer;
function toast(message) {$('#toast').textContent=message;$('#toast').classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').classList.remove('visible'),4500);}
function download(name,content,type) {const url=URL.createObjectURL(new Blob([content],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function showDialog(kind) {
  state.playing=false;updateDynamic();const r=race();
  const content=kind==='source'?`<span class="eyebrow">PROCEDENCIA</span><h2 id="dialog-title">${r.source.kind==='demo'?'Una demo para pensar el producto.':'Del GPS real a tu pantalla.'}</h2><p>${r.source.kind==='demo'?'Los nombres, recorridos, velocidades, ganancias y eje de viento de esta sesión son sintéticos. Sirven para explorar cómo funcionaría el análisis; no son resultados del proyecto.':`Fuente: ${h(r.source.label)}. Recorrido y velocidades provienen del archivo procesado. Los campos ausentes permanecen vacíos. ${isGpsOnly(r)?'GPS preparado con las reglas de limpieza del backend. Los puestos, ganancias y viento todavía no están calculados para esta regata.':isBackend(r)?`Posiciones sincronizadas a 1 s y visualizadas cada ${r.source.samplingSeconds??5} s. Los puestos comparan barcos en la misma pierna e instante; no son el puesto general de regata. Las ganancias se muestran al final de los últimos 30 s.`:r.source.samplingSeconds?`Para visualizar se conserva una observación por intervalo de ${r.source.samplingSeconds} s, además de los cambios de pierna y segmento. No se interpolan posiciones.`:''}`}</p>${r.analysis?.reference?`<p>Referencia inicial: pierna ${r.analysis.reference.leg_index+1}, declarada de ceñida.<br>${h(r.analysis.reference.confirmation)}</p>`:''}${r.analysis?`<p>${h(isGpsOnly(r)&&analysisIssue(r)?pendingExplanation(r):r.analysis.description)} ${isGpsOnly(r)?'Se conservan observaciones existentes; no se asigna una dirección de viento por defecto.':isBackend(r)?'Se requieren todos los rivales seleccionados al inicio; si falta alguno, el resultado queda vacío.':`Se usan ventanas sin cambios de pierna ni huecos y al menos tres barcos. El eje del viento es experimental y ambiguo en 180°; los giros GPS no confirman viradas o trasluchadas.`}</p>`:''}<p>El replay y las ganancias observadas corresponden a una revisión posterior a la regata. No son recomendaciones en tiempo real.</p>${r.source.kind==='local'?`<p>La sesión se sirve desde tu computadora. El tiempo cero corresponde a la primera observación conservada de la regata; no necesariamente a la largada.</p>${r.source.backendCommit?`<p>Procesamiento: <code>${h(r.source.schema)}</code><br>Commit: <code>${h(r.source.backendCommit.slice(0,12))}</code></p>`:''}`:''}`:
  kind==='import'?`<span class="eyebrow">UNA NUEVA SESIÓN</span><h2 id="dialog-title">Traé tu regata al análisis.</h2><p>Cargá un archivo JSON de Sail-Data. Podrás explorar el recorrido, reproducirlo y comparar tus barcos.</p><div class="import-zone">${icon('upload',30)}<strong>Archivo de sesión .json</strong><span>Hasta 32 MiB · se abre solo en este navegador</span><button class="button button-primary" data-action="choose-file">Seleccionar archivo</button></div><p class="dialog-note">La sesión real se carga automáticamente al abrir la página. Para agregar otras regatas, generá un JSON con el adaptador del proyecto. El ejemplo de abajo es sintético.</p><button class="text-button" data-action="example">Descargar un JSON de ejemplo ${icon('download',16)}</button>`:
  `<span class="eyebrow">BIENVENIDA A SAIL-DATA</span><h2 id="dialog-title">Una regata. Más de una perspectiva.</h2><ol class="help-steps"><li><strong>Elegí tu barco.</strong><span>La lista de la izquierda centra el análisis. Marcá hasta tres para compararlos.</span></li><li><strong>Volvé a ese instante.</strong><span>Reproducí la sesión, mové la línea de tiempo o abrí uno de los momentos clave.</span></li><li><strong>Conectá recorrido y velocidad.</strong><span>El mapa, las métricas y el gráfico comparten el mismo reloj.</span></li></ol><p>Cada barco tiene un color. Si hay ganancias calculadas, podés colorear el recorrido por ganancia o pérdida. Un dato ausente aparece como «—»; nunca se reemplaza por cero.</p><div class="shortcut-row"><kbd>espacio</kbd> reproducir / pausar <kbd>←</kbd><kbd>→</kbd> mover 5 segundos</div>`;
  $('#info-dialog').innerHTML=`<button class="dialog-close icon-button" data-action="close-dialog" aria-label="Cerrar ventana">${icon('close')}</button>${content}`;$('#info-dialog').showModal();
}

document.addEventListener('click',event=>{
  const target=event.target.closest('[data-action],[data-boat],[data-race],[data-time],[data-leg],[data-metric],[data-chart],[data-leg-replay]');if(!target)return;
  if(target.dataset.legReplay!=null){
    const index=Number(target.dataset.legReplay),id=target.dataset.replayBoat;
    const time=legReplayTime(race(),id,index);if(time==null)return;
    state.reviewRange=null;state.boatId=id;state.leg=String(index);state.time=time;state.playing=false;state.view='analysis';render();
    $('#map-card').scrollIntoView({block:'start'});return;
  }
  if(target.dataset.boat){selectBoat(target.dataset.boat);return;}
  if(target.dataset.race){openRace(target.dataset.race);return;}
  if(target.dataset.time){state.reviewRange=null;state.time=Number(target.dataset.time);state.playing=false;render();return;}
  if(target.dataset.leg){state.reviewRange=null;state.leg=target.dataset.leg;state.playing=false;state.time=timeBounds()[0];render();return;}
  if(target.dataset.metric){state.chartMetric=target.dataset.metric;render();return;}
  if(target.dataset.chart){const rect=target.getBoundingClientRect();state.playing=false;setTime(Number(target.dataset.start)+((((event.clientX-rect.left)/rect.width)*900-34)/(900-48))*(Number(target.dataset.end)-Number(target.dataset.start)));return;}
  const action=target.dataset.action;
  if(action==='review-note'){draftReview(race().id,{boatId:state.boatId,start:state.time,end:state.reviewRange?.end??state.time,eventId:null});setView('maneuvers');return;}
  if(action==='clear-review'){state.reviewRange=null;render();return;}
  if(action==='retry'){connectSession();return;}
  if(action==='demo'){connectionAttempt++;useSession(demoSession);return;}
  if(['analysis','library','compare','quality','legs','maneuvers'].includes(action)){setView(action);return;}
  if(action==='play'){if(state.time>=timeBounds()[1])state.time=timeBounds()[0];state.playing=!state.playing;updateDynamic();}
  if(action==='restart'){state.playing=false;setTime(timeBounds()[0]);}
  if(action==='speed'){state.speed=({1:4,4:8,8:16,16:1})[state.speed];target.textContent=`${state.speed}×`;}
  if(action==='zoom-in'){state.zoom=Math.min(2.5,state.zoom+.25);updateMap();}
  if(action==='zoom-out'){state.zoom=Math.max(.5,state.zoom-.25);updateMap();}
  if(action==='fit'){state.zoom=1;updateMap();}
  if(action==='color'){if(!boat().points.some(p=>finite(p.gainM))){toast('Todavía no hay ganancias calculadas para colorear el recorrido.');return;}state.colorMode=state.colorMode==='gain'?'boat':'gain';render();}
  if(action==='chart'){$('#chart-section').scrollIntoView({behavior:'smooth',block:'center'});$('#chart-section').focus({preventScroll:true});}
  if(action==='sidebar'){document.body.classList.toggle('sidebar-open');$('#boat-search').focus();}
  if(['help','source','import'].includes(action))showDialog(action);
  if(action==='close-dialog')$('#info-dialog').close();
  if(action==='choose-file')$('#file-input').click();
  if(action==='example')download('sail-data-demo.json',JSON.stringify(demoSession),'application/json');
  if(action==='export'){
    const legs=state.view==='legs';
    if(legs&&!race().legSummary){toast('Esta sesión todavía no tiene resumen por pierna.');return;}
    download(`sail-data-${race().id.replace(/[^a-z0-9-]/gi,'')}-${legs?'piernas':'resumen'}.csv`,legs?legSummaryCsv(race(),state.selected,state.legReference):csvSummary(race(),state.selected),'text/csv;charset=utf-8');
    toast('Resumen exportado para los barcos seleccionados.');
  }
});
document.addEventListener('change',event=>{
  const id=event.target.dataset.select;if(!id)return;
  if(event.target.checked){if(state.selected.length>=3){event.target.checked=false;toast('Podés comparar hasta 3 barcos. Desmarcá uno para sumar otro.');return;}state.selected.push(id);}
  else {if(state.selected.length===1){event.target.checked=true;toast('Mantené al menos un barco seleccionado.');return;}state.selected=state.selected.filter(x=>x!==id);if(state.boatId===id)state.boatId=state.selected[0];}
  render();
});
document.addEventListener('keydown',event=>{
  if(event.key==='Enter'&&event.target.matches('.map-boat')){selectBoat(event.target.dataset.boat);return;}
  if(!race()||$('#info-dialog').open||event.target.closest('input,select,textarea,button')||['library','legs','maneuvers'].includes(state.view))return;
  if(event.code==='Space'){event.preventDefault();state.playing=!state.playing;updateDynamic();}
  if(event.key==='ArrowRight'||event.key==='ArrowLeft'){event.preventDefault();state.playing=false;setTime(state.time+(event.key==='ArrowRight'?5:-5));}
});
$('#file-input').addEventListener('change',async event=>{
  const file=event.target.files[0];if(!file)return;
  try {
    if(file.size>32*1024*1024)throw new Error('El archivo supera 32 MiB. Exportá un subconjunto de la regata.');
    const session=validateSession(JSON.parse(await file.text()));
    state.catalog=null;raceLoadAttempt++;state.pendingRace=null;const ids=new Set(session.races.map(r=>r.id));state.races=[...state.races.filter(r=>r.source.kind===session.races[0].source.kind&&!ids.has(r.id)),...session.races];connectionAttempt++;
    $('#info-dialog').close();openRace(session.races[0].id);toast(`${session.races.length} regata${session.races.length>1?'s':''} cargada${session.races.length>1?'s':''}.`);
  } catch(error) {toast(error instanceof SyntaxError?'El archivo no contiene un JSON válido.':error.message);}
  event.target.value='';
});
let lastFrame=0,accumulated=0;
function tick(now) { const elapsed=lastFrame?Math.min(250,now-lastFrame):0;lastFrame=now;if(state.playing&&state.view!=='library'){accumulated+=elapsed;if(accumulated>=150){const next=state.time+accumulated/1000*state.speed;accumulated=0;if(next>=timeBounds()[1])state.playing=false;setTime(next);}}else accumulated=0;requestAnimationFrame(tick); }
if(new URLSearchParams(location.search).get('demo')==='1')useSession(demoSession);else connectSession();
requestAnimationFrame(tick);
