import { escapeHtml as h, number, clock, finite } from './domain.js';
import { defaultReview, validateReview } from './review.js';
import { validateManeuvers, maneuverLabels, median, nearbyGains, markComparisons, percentDifference, filteredEvents } from './maneuvers.js';

const sessions=new Map(),drafts=new Map();
const statuses={pending:'Pendiente',confirmed:'Confirmada',discarded:'Descartada'};
const speed=v=>finite(v)?`${number(v,2)} kn`:'No calculable';
const gain=v=>finite(v)?`<span class="${v>=0?'positive':'negative'}">${v>0?'+':''}${number(v,1)} m</span>`:'No calculable';
const pct=v=>finite(v)?`${v>0?'+':''}${number(v,1)} %`:'—';
const timeText=t=>{const tenths=Math.round(t*10);return `${clock(Math.floor(tenths/10))}${tenths%10?`.${tenths%10}`:''}`;};
const parseTime=value=>{const parts=value.trim().replace(',','.').split(':').map(Number);return parts.length===2&&parts[0]>=0&&parts[1]>=0&&parts[1]<60?parts[0]*60+parts[1]:parts.length===1?parts[0]:NaN;};
const boatName=(s,id)=>s.context.race.boats.find(b=>b.id===id)?.name??s.data?.boats.find(b=>b.id===id)?.name??id;
export function draftReview(raceId,draft){drafts.set(raceId,draft);}

async function load(s){
  s.loading=true;s.error='';draw(s);
  const {race,generation}=s.context;
  if(!generation){s.loaded=true;s.loading=false;s.review=null;s.data=null;draw(s);return;}
  const results=await Promise.allSettled([
    fetch(`./api/maneuvers/${encodeURIComponent(race.id)}?generation=${encodeURIComponent(generation)}`,{cache:'no-store'}).then(async r=>{if(r.status===404)return null;if(r.status===409)throw new Error('La biblioteca cambió. Recargá la página.');if(!r.ok)throw new Error('No se pudo cargar el análisis de maniobras.');return validateManeuvers(await r.json(),race.id);}),
    fetch(`./api/reviews/${encodeURIComponent(race.id)}`,{cache:'no-store'}).then(async r=>{if(!r.ok)throw new Error('No se pudo abrir la revisión local.');return validateReview(await r.json(),race.duration);})
  ]);
  s.data=results[0].status==='fulfilled'?results[0].value:null;
  s.review=results[1].status==='fulfilled'?results[1].value:null;
  s.error=results.filter(r=>r.status==='rejected').map(r=>r.reason.message).join(' ');
  s.loading=false;s.loaded=true;draw(s);
}

export function mountManeuvers(container,context){
  const key=`${context.race.id}:${context.generation??'imported'}`;
  let s=sessions.get(key);
  if(!s){s={data:null,review:null,loaded:false,loading:false,busy:false,error:'',message:'',tab:'events',filter:{boat:'selected',leg:'all',type:'all',status:'active'},limit:20,actor:{name:'',role:'coach'},draft:null,formValues:{}};sessions.set(key,s);try{const a=JSON.parse(localStorage.getItem('sail-review-author'));if(a&&typeof a.name==='string'&&['coach','sailor'].includes(a.role))s.actor=a;}catch{}}
  s.container=container;s.context=context;
  if(drafts.has(context.race.id)){s.draft=drafts.get(context.race.id);drafts.delete(context.race.id);delete s.formValues.note;s.tab='notes';}
  draw(s);
  if(!s.loaded&&!s.loading)load(s);
}

function actor(s){
  if(!s.actor.name.trim()){s.message='Escribí tu nombre para registrar la revisión.';draw(s);s.container.querySelector('[name="reviewAuthor"]')?.focus();return null;}
  return {author:s.actor.name.trim(),role:s.actor.role};
}

async function save(s,change){
  if(s.busy||!s.review)return false;
  const next=structuredClone(s.review);change(next);
  try{validateReview(next,s.context.race.duration);}catch(e){s.error=e.message;draw(s);return false;}
  s.busy=true;s.error='';draw(s);
  try{
    const response=await fetch(`./api/reviews/${encodeURIComponent(s.context.race.id)}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(next)});
    if(response.status===409){await load(s);throw new Error('Otra ventana modificó la revisión. Se cargó la versión actual; repetí tu cambio.');}
    if(!response.ok)throw new Error('No se pudo guardar. Tu revisión anterior sigue disponible.');
    s.review=validateReview(await response.json(),s.context.race.duration);s.message='Guardado en esta computadora.';return true;
  }catch(e){s.error=e.message;return false;}
  finally{s.busy=false;draw(s);}
}

function settingsHtml(s){
  const v=s.review?.settings??defaultReview().settings;
  return `<details class="maneuver-settings"><summary>Parámetros de esta regata</summary><form data-m-form="settings"><label>Ventana antes/después de boya (s)<input name="markWindowS" type="number" min="1" max="60" value="${v.markWindowS}" required></label><label>Pasos anteriores y posteriores<input name="markNeighbors" type="number" min="1" max="100" value="${v.markNeighbors}" required></label><label>Rivales cercanos para maniobras<input name="maneuverNeighbors" type="number" min="1" max="200" value="${v.maneuverNeighbors}" required></label><button class="button" ${s.busy||!s.review?'disabled':''}>Guardar parámetros</button></form><p>Los pasos cercanos se eligen por orden temporal en el mismo control y clase. En las maniobras, por cercanía en avance al inicio; sus identidades se mantienen en ambas ventanas.</p></details>`;
}

function eventHtml(s,e,index){
  const status=s.review?.decisions[e.id]?.status??'pending',review=s.review??defaultReview();
  const near=nearbyGains(e,review.settings.maneuverNeighbors);
  const peers=s.context.selected.filter(id=>id!==e.boatId).map(id=>({id,row:e.comparisons.find(c=>c.boatId===id)}));
  const recovery=e.recoveryStatus==='recovered'?`${number(e.recoveryS,1)} s`:e.recoveryStatus==='not_recovered'?'No recuperó antes del límite observado':'No calculable';
  return `<details class="maneuver-card" data-m-card="${h(e.id)}" ${index===0?'open':''}><summary><span><strong>${maneuverLabels[e.type]} · ${h(boatName(s,e.boatId))}</strong><small>${clock(e.start)} · Pierna ${e.leg+1}${e.markSequences?.length?` · En paso de boya ${e.markSequences.join(', ')}`:''}</small></span><span class="review-status ${status}">${statuses[status]}</span></summary><div class="maneuver-body"><dl class="maneuver-metrics"><div><dt>Entrada · 10 s previos</dt><dd>${speed(e.entryKnots)}</dd></div><div><dt>Mínima durante el giro</dt><dd>${speed(e.minimumKnots)}</dd></div><div><dt>Salida · 5 s estables</dt><dd>${speed(e.exitKnots)}</dd></div><div><dt>Duración del giro</dt><dd>${number(e.end-e.start,1)} s</dd></div><div><dt>Recuperación desde el inicio</dt><dd>${recovery}</dd></div></dl>
  <p class="maneuver-caption">Recuperación: 95 % de la velocidad de entrada sostenida 3 s después del giro. Observación hasta ${clock(e.recoveryLimitS)} (siguiente maniobra o fin del registro/recorrido).</p>
  <div class="maneuver-table-scroll"><table><caption>Avance ganado o perdido frente a rivales</caption><thead><tr><th>Referencia</th><th>A los 30 s</th><th>Hasta recuperar${finite(e.recoveryS)?` · ${number(e.recoveryS,1)} s`:''}</th></tr></thead><tbody><tr><th>Cercanos · ${near.count} rivales</th><td>${gain(near.gain30M)}</td><td>${gain(near.gainRecoveryM)}</td></tr>${peers.map(({id,row})=>`<tr><th>${h(boatName(s,id))}</th><td>${gain(row?.gain30M)}</td><td>${gain(row?.gainRecoveryM)}</td></tr>`).join('')}</tbody></table></div>
  <p class="maneuver-caption">${e.wind.fromDeg==null?'Sin referencia de viento utilizable: tipo sin clasificar.':`Viento estimado desde ${number(e.wind.fromDeg,0)}°${e.wind.source==='held_previous'?` · retenido${finite(e.wind.ageS)?` hace ${number(e.wind.ageS,0)} s`:''}`:''}.`} Detección GPS pendiente de validación humana. Las diferencias de avance describen lo ocurrido; no atribuyen toda la pérdida a la maniobra.</p>
  <div class="maneuver-actions"><button class="button" data-m-play="${h(e.id)}">Ver en replay</button><button class="button" data-m-note="${h(e.id)}">Señalar para revisar</button>${['confirmed','discarded','pending'].map(value=>`<button class="button ${status===value?'is-selected':''}" data-m-decision="${value}" data-event-id="${h(e.id)}" ${!s.review||s.busy?'disabled':''}>${{confirmed:'Confirmar',discarded:'Descartar',pending:'Dejar pendiente'}[value]}</button>`).join('')}</div>${s.review?.decisions[e.id]?`<p class="maneuver-caption">Última revisión: ${h(s.review.decisions[e.id].author)}.</p>`:''}</div></details>`;
}

function markHtml(s,m,index){
  const c=markComparisons(s.data,m,(s.review??defaultReview()).settings,s.context.selected);
  const row=(name,value)=>`<tr><th>${h(name)}</th><td>${speed(value.entry.value)}<small>${value.entry.count}/${value.entry.total} válidos</small></td><td>${pct(percentDifference(c.own.entry.value,value.entry.value))}</td><td>${speed(value.exit.value)}<small>${value.exit.count}/${value.exit.total} válidos</small></td><td>${pct(percentDifference(c.own.exit.value,value.exit.value))}</td></tr>`;
  return `<details class="maneuver-card" data-m-card="${h(m.id)}" ${index===0?'open':''}><summary><span><strong>Boya ${h(m.label)} · ${h(boatName(s,m.boatId))}</strong><small>${clock(m.time)} · Paso ${m.sequence} · Pierna ${m.leg+1}</small></span></summary><div class="maneuver-body"><dl class="maneuver-metrics"><div><dt>Velocidad de entrada</dt><dd>${speed(c.own.entry.value)}</dd><small>${number(c.own.entry.coverage*100,0)} % de cobertura</small></div><div><dt>Velocidad de salida</dt><dd>${speed(c.own.exit.value)}</dd><small>${number(c.own.exit.coverage*100,0)} % de cobertura</small></div></dl><div class="maneuver-table-scroll"><table><caption>Comparación en el mismo paso de boya</caption><thead><tr><th>Referencia</th><th>Entrada</th><th>Diferencia</th><th>Salida</th><th>Diferencia</th></tr></thead><tbody>${row('Promedio de la flota',c.fleet)}${row('Promedio de cercanos',c.near)}${c.selected.map(r=>row(boatName(s,r.boatId),r)).join('')}</tbody></table></div><p class="maneuver-caption">Diferencia positiva: tu velocidad fue mayor. Cada barco se mide alrededor de su propio paso. La flota puede atravesar la boya en condiciones distintas. Un hueco deja la velocidad sin calcular; los promedios indican cuántos barcos aportan datos.</p><div class="maneuver-actions"><button class="button" data-m-play="${h(m.id)}">Ver paso en replay</button><button class="button" data-m-note="${h(m.id)}">Señalar para revisar</button></div></div></details>`;
}

function notesHtml(s){
  const draft=s.draft??{boatId:s.context.focused,start:s.context.time,end:s.context.time,eventId:null};
  return `<section class="review-notes"><h3>Señalamientos y respuestas</h3><p>Elegí destinatarios por nombre y dejá una observación sobre una maniobra o cualquier intervalo.</p><form class="review-note-form" data-m-form="note"><label>Barco<select name="boatId" aria-label="Barco">${s.context.race.boats.map(b=>`<option value="${h(b.id)}" ${b.id===draft.boatId?'selected':''}>${h(b.name)}</option>`).join('')}</select></label><label>Desde (mm:ss)<input name="start" value="${timeText(draft.start)}" required></label><label>Hasta (mm:ss)<input name="end" value="${timeText(draft.end)}" required></label><label class="review-wide">Destinatarios (separados por coma)<input name="recipients" placeholder="Nombres de los regatistas" maxlength="3000"></label><label class="review-wide">Observación<textarea name="text" rows="3" maxlength="4000" required placeholder="Qué debería revisar el regatista"></textarea></label><button class="button" ${!s.review||s.busy?'disabled':''}>Guardar señalamiento</button></form>
  <div class="review-note-list">${[...(s.review?.notes??[])].reverse().map(n=>`<article class="review-note"><div class="review-note-heading"><strong>${h(boatName(s,n.boatId))} · ${clock(n.start)}${n.end!==n.start?`–${clock(n.end)}`:''}</strong><span class="review-status ${n.status}">${n.status==='reviewed'?'Revisado':'Pendiente de revisar'}</span></div><p class="review-note-text">${h(n.text)}</p><p class="maneuver-caption">${h(n.author)} · ${n.role==='coach'?'Entrenador':'Regatista'}${n.recipients.length?` · Para: ${n.recipients.map(h).join(', ')}`:''}</p><div class="maneuver-actions"><button class="button" data-m-note-play="${h(n.id)}">Ver intervalo</button><button class="button" data-m-reviewed="${h(n.id)}" ${s.busy?'disabled':''}>${n.status==='reviewed'?'Volver a pendiente':'Marcar revisado'}</button></div>${n.replies.map(r=>`<blockquote><strong>${h(r.author)}</strong><p class="review-note-text">${h(r.text)}</p></blockquote>`).join('')}<form data-m-form="reply" data-note-id="${h(n.id)}"><label>Responder<textarea name="text" rows="2" maxlength="4000" required></textarea></label><button class="button" ${s.busy?'disabled':''}>Guardar respuesta</button></form></article>`).join('')||'<p>Todavía no hay señalamientos en esta regata.</p>'}</div></section>`;
}

function draw(s){
  const root=s.container;if(!root?.isConnected)return;
  const expanded=new Set([...root.querySelectorAll('[data-m-card][open]')].map(el=>el.dataset.mCard));
  const settingsOpen=root.querySelector('.maneuver-settings')?.open;
  const data=s.data,review=s.review??defaultReview();
  const events=data?filteredEvents(data,review,s.filter,s.context.selected):[];
  const included=events.filter(e=>(review.decisions[e.id]?.status??'pending')!=='discarded');
  const marks=data?data.marks.filter(m=>(s.filter.boat==='selected'?s.context.selected.includes(m.boatId):m.boatId===s.filter.boat)&&(s.filter.leg==='all'||m.leg===Number(s.filter.leg))).sort((a,b)=>a.time-b.time):[];
  const legs=[...new Set([...(data?.events??[]),...(data?.marks??[])].map(e=>e.leg))].sort((a,b)=>a-b);
  root.innerHTML=`<section class="maneuver-panel"><div class="maneuver-heading"><div><span class="eyebrow">ANÁLISIS Y REVISIÓN</span><h2>Maniobras</h2><p>Encontrá las maniobras que querés trabajar y dejá una devolución.</p></div><div class="review-actor"><label>Tu nombre<input name="reviewAuthor" maxlength="100" value="${h(s.actor.name??'')}" placeholder="Nombre de quien revisa"></label><label>Rol<select name="reviewRole" aria-label="Rol"><option value="coach" ${s.actor.role==='coach'?'selected':''}>Entrenador</option><option value="sailor" ${s.actor.role==='sailor'?'selected':''}>Regatista</option></select></label></div></div>
  <p class="maneuver-caption">Revisión local, guardada en esta computadora. Ambos roles pueden confirmar, descartar y responder. Los destinatarios son nombres de referencia; no se envían avisos.</p><div class="maneuver-message" role="status">${h(s.error||s.message||'')}${s.error?'<button class="text-button" data-m-retry>Volver a cargar</button>':''}</div>
  ${s.loading?'<p role="status">Cargando análisis y revisión…</p>':''}${!s.context.generation?'<p>La revisión persistente está disponible para las regatas de la biblioteca local.</p>':''}
  <div class="maneuver-tabs" role="tablist" aria-label="Secciones de maniobras">${[['events','Viradas y trasluchadas'],['marks','Pasos de boya'],['notes','Revisión']].map(([value,label])=>`<button role="tab" aria-selected="${s.tab===value}" data-m-tab="${value}">${label}</button>`).join('')}</div>${settingsHtml(s)}
  ${s.tab!=='notes'?`<div class="maneuver-filters"><label>Barco<select data-m-filter="boat"><option value="selected">Barcos seleccionados</option>${s.context.race.boats.map(b=>`<option value="${h(b.id)}" ${s.filter.boat===b.id?'selected':''}>${h(b.name)}</option>`).join('')}</select></label><label>Pierna<select data-m-filter="leg"><option value="all">Todas</option>${legs.map(i=>`<option value="${i}" ${s.filter.leg===String(i)?'selected':''}>${i+1}</option>`).join('')}</select></label>${s.tab==='events'?`<label>Tipo<select data-m-filter="type"><option value="all">Todos</option>${Object.entries(maneuverLabels).map(([v,l])=>`<option value="${v}" ${s.filter.type===v?'selected':''}>${l}</option>`).join('')}</select></label><label>Revisión<select data-m-filter="status">${[['active','Pendientes y confirmadas'],['confirmed','Solo confirmadas'],['pending','Solo pendientes'],['discarded','Descartadas']].map(([v,l])=>`<option value="${v}" ${s.filter.status===v?'selected':''}>${l}</option>`).join('')}</select></label>`:''}</div>`:''}
  ${s.tab==='notes'?notesHtml(s):!data?'<p class="maneuver-empty">Esta regata todavía no tiene análisis de maniobras preparado. Podés guardar señalamientos desde Revisión o desde el replay.</p>':s.tab==='events'?`<div class="maneuver-stats"><span><strong>${included.filter(e=>e.type==='tack').length}</strong> viradas</span><span><strong>${included.filter(e=>e.type==='gybe').length}</strong> trasluchadas</span><span><strong>${included.filter(e=>e.type==='unclassified').length}</strong> sin clasificar</span><span><strong>${finite(median(included.map(e=>e.recoveryS)))?`${number(median(included.map(e=>e.recoveryS)),1)} s`:'—'}</strong> recuperación mediana · ${included.filter(e=>e.recoveryS!=null).length} calculadas</span></div><p class="maneuver-caption">Estadísticas de esta selección. Incluyen pendientes y confirmadas; excluyen descartadas. ${included.filter(e=>!review.decisions[e.id]||review.decisions[e.id].status==='pending').length} pendientes de revisión.</p><div class="maneuver-list">${events.slice(0,s.limit).map((e,i)=>eventHtml(s,e,i)).join('')||'<p>No hay detecciones para estos filtros.</p>'}</div>${events.length>s.limit?'<button class="button" data-m-more>Mostrar más maniobras</button>':''}`:`<p>Entrada y salida: promedios de los ${review.settings.markWindowS} s inmediatamente anteriores y posteriores al paso registrado.</p><div class="maneuver-list">${marks.slice(0,s.limit).map((m,i)=>markHtml(s,m,i)).join('')||'<p>No hay pasos de boya para estos filtros.</p>'}</div>${marks.length>s.limit?'<button class="button" data-m-more>Mostrar más pasos</button>':''}`}
  </section>`;
  if(expanded.size)root.querySelectorAll('[data-m-card]').forEach(el=>{el.open=expanded.has(el.dataset.mCard);});
  if(settingsOpen)root.querySelector('.maneuver-settings').open=true;
  for(const form of root.querySelectorAll('[data-m-form]')){const saved=s.formValues[form.dataset.mForm+(form.dataset.noteId??'')];if(saved)for(const [name,value] of Object.entries(saved)){const field=form.elements.namedItem(name);if(field)field.value=value;}}
  root.oninput=event=>{captureForm(s,event.target.form);if(event.target.name==='reviewAuthor'){s.actor.name=event.target.value;rememberActor(s);}};
  root.onchange=event=>{captureForm(s,event.target.form);if(event.target.name==='reviewRole'){s.actor.role=event.target.value;rememberActor(s);}if(event.target.dataset.mFilter){s.filter[event.target.dataset.mFilter]=event.target.value;s.limit=20;draw(s);}};
  root.onclick=event=>handleClick(s,event);
  root.onsubmit=event=>handleSubmit(s,event);
}

function rememberActor(s){try{localStorage.setItem('sail-review-author',JSON.stringify(s.actor));}catch{}}
function captureForm(s,form){if(form?.dataset.mForm)s.formValues[form.dataset.mForm+(form.dataset.noteId??'')]=Object.fromEntries(new FormData(form));}

function findEvent(s,id){return s.data?.events.find(e=>e.id===id)??s.data?.marks.find(e=>e.id===id);}
function eventRange(s,e){const start=e.start??e.time,end=e.end??e.time;return {boatId:e.boatId,start:Math.max(0,start-10),end:Math.min(s.context.race.duration,Math.max(start+30,e.recoveryEndS??end)+5),eventId:e.id};}

async function handleClick(s,event){
  const el=event.target.closest('button');if(!el||!s.container.contains(el))return;
  if(el.dataset.mTab){s.tab=el.dataset.mTab;s.limit=20;draw(s);return;}
  if(el.hasAttribute('data-m-more')){s.limit+=20;draw(s);return;}
  if(el.hasAttribute('data-m-retry')){await load(s);return;}
  if(el.dataset.mPlay){const e=findEvent(s,el.dataset.mPlay);if(e)s.context.onReplay(eventRange(s,e));return;}
  if(el.dataset.mNote){const e=findEvent(s,el.dataset.mNote);if(e){s.draft=eventRange(s,e);delete s.formValues.note;s.tab='notes';draw(s);s.container.querySelector('[name="text"]')?.focus();}return;}
  if(el.dataset.mDecision){const who=actor(s);if(!who)return;await save(s,r=>{r.decisions[el.dataset.eventId]={status:el.dataset.mDecision,...who,updatedAt:new Date().toISOString()};});return;}
  if(el.dataset.mNotePlay){const n=s.review?.notes.find(n=>n.id===el.dataset.mNotePlay);if(n)s.context.onReplay({boatId:n.boatId,start:n.start,end:n.end>n.start?n.end:Math.min(s.context.race.duration,n.start+30)});return;}
  if(el.dataset.mReviewed){const who=actor(s);if(!who)return;await save(s,r=>{const n=r.notes.find(n=>n.id===el.dataset.mReviewed);n.status=n.status==='reviewed'?'pending':'reviewed';n.updatedAt=new Date().toISOString();});}
}

async function handleSubmit(s,event){
  const form=event.target;if(!form.dataset.mForm)return;event.preventDefault();
  captureForm(s,form);const values=new FormData(form),kind=form.dataset.mForm;
  if(kind==='settings'){await save(s,r=>{for(const key of Object.keys(r.settings))r.settings[key]=Number(values.get(key));});return;}
  const who=actor(s);if(!who)return;
  const now=new Date().toISOString();
  if(kind==='note'){
    const start=parseTime(String(values.get('start'))),end=parseTime(String(values.get('end')));
    if(!finite(start)||!finite(end)||start<0||end<start||end>s.context.race.duration){s.error='Revisá el intervalo: debe estar dentro del registro y terminar después del inicio.';draw(s);return;}
    const note={id:crypto.randomUUID(),boatId:String(values.get('boatId')),eventId:s.draft?.eventId??null,start,end,text:String(values.get('text')).trim(),...who,recipients:String(values.get('recipients')).split(',').map(v=>v.trim()).filter(Boolean),status:'pending',createdAt:now,updatedAt:now,replies:[]};
    if(await save(s,r=>r.notes.push(note))){s.draft=null;delete s.formValues.note;draw(s);}
  }
  if(kind==='reply'&&await save(s,r=>{const n=r.notes.find(n=>n.id===form.dataset.noteId);n.replies.push({id:crypto.randomUUID(),text:String(values.get('text')).trim(),...who,createdAt:now});n.updatedAt=now;})){delete s.formValues['reply'+form.dataset.noteId];draw(s);}
}
