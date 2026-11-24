import { escapeHtml as h, finite, number } from './domain.js';

const decisions={
  waiting_for_new_races:'En espera de nuevas regatas',
  insufficient_usable_races:'Datos insuficientes para evaluar el candidato',
  retained:'Se mantuvo el modelo activo',
  promoted:'Se activó el modelo candidato',
};
const labels={
  active:'Modelo anterior',
  train_mean:'Media de entrenamiento',
  damped_relative_vmg:'VMG atenuada',
  zero:'Ganancia cero',
};
const modelNames={
  gps:'Ridge con GPS',
  gps_wind:'Ridge con GPS y viento',
  gradient_boosting:'Gradient boosting con GPS y viento',
};
const date=value=>new Date(value).toLocaleString('es-AR',{dateStyle:'short',timeStyle:'short'});
const metres=value=>finite(value)?`${number(value,2)} m`:'—';
const count=value=>number(value,0);

export function predictorStatusHtml(catalog) {
  const status=catalog.predictor;
  if(!status) return '';
  const races=catalog.races.filter(r=>Object.hasOwn(status.races??{},r.id));
  const stats=races.map(r=>status.races[r.id]);
  const labeled=stats.reduce((total,r)=>total+r.labeled,0);
  const predicted=stats.reduce((total,r)=>total+r.predicted,0);
  const evaluated=stats.filter(r=>finite(r.maeM));
  const mae=evaluated.length?evaluated.reduce((total,r)=>total+r.maeM,0)/evaluated.length:null;
  const evaluation=status.lastEvaluation;
  const modelName=modelNames[status.modelName];
  const headline=status.failedAt?'Falló la última actualización':status.current?(decisions[status.decision]??'Modelo actualizado'):'La biblioteca tiene cambios pendientes';
  return `<details class="predictor-status"><summary>Estado del modelo <span>${h(headline)}</span></summary>
    ${status.failedAt?`<p>Intento fallido el ${h(date(status.failedAt))}. El detalle está en el informe local de errores.</p>`:''}
    ${status.updatedAt?`<p>Última publicación ${h(date(status.updatedAt))} · ${h(modelName??'Modelo')} <code title="${h(status.modelId)}">${h(status.modelId?.slice(0,12))}</code></p>
    <dl><div><dt>Cobertura de ventanas con ganancia observada</dt><dd>${count(predicted)} de ${count(labeled)}${labeled?` · ${number(100*predicted/labeled)} %`:''}</dd></div>
    <div><dt>MAE promedio por regata de la publicación</dt><dd>${metres(mae)}</dd></div>
    <div><dt>Para la próxima evaluación</dt><dd>${count(status.pendingRaces)} de ${count(status.minRaces)} regatas · ${count(status.pendingEvents)} de ${count(status.minEvents)} campeonatos</dd></div></dl>`:''}
    ${evaluation?`<h3>Última evaluación en campeonatos reservados</h3><p>${h(date(evaluation.at))} · ${h(decisions[evaluation.decision])} · ${count(evaluation.races)} regatas</p>
    <dl><div><dt>${h(modelNames[evaluation.candidate]??'Candidato')}</dt><dd>${metres(evaluation.candidateMaeM)}</dd></div>${Object.entries(evaluation.benchmarksMaeM??{}).map(([key,mae])=>`<div><dt>${h(labels[key]??key)}</dt><dd>${metres(mae)}</dd></div>`).join('')}</dl>`:''}
    ${races.length?`<div class="predictor-status-table"><table><caption>Ventanas y error por regata en el replay</caption><thead><tr><th scope="col">Regata</th><th scope="col">Ventanas estimadas / con ganancia observada</th><th scope="col">MAE</th></tr></thead><tbody>${races.map((r,i)=>`<tr><th scope="row">${h(r.name)} · ${h(r.event)}</th><td>${count(stats[i].predicted)} / ${count(stats[i].labeled)}</td><td>${metres(stats[i].maeM)}</td></tr>`).join('')}</tbody></table></div>`:''}
  </details>`;
}
