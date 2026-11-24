import { escapeHtml as h, finite, number, clock } from './domain.js';
import { compareLeg, legReplayTime } from './leg-summary.js';

const seconds = value => finite(value) ? `${number(value,1)} s` : '—';
const duration = value => finite(value) ? `${clock(value)}${value%1 ? `,${Math.floor((value%1)*10)}` : ''}` : '—';
const gap = value => finite(value) ? value===0 ? '0 s' : `${value>0?'+':'−'}${seconds(Math.abs(value))}` : '—';
const change = value => !finite(value) ? '—' : Math.abs(value)<.05 ? 'Sin cambio' : `<span class="${value<0?'positive':'negative'}">${value<0?'Recuperó':'Perdió'} ${seconds(Math.abs(value))}</span>`;

export function legSummaryHtml(race, selectedIds, referenceId) {
  if (!race.legSummary) return `<section class="leg-summary-panel"><h2>Resumen por pierna</h2><p>Esta sesión todavía no incluye el resumen calculado con el GPS completo y los pasos por controles.</p><p>Las sesiones anteriores siguen disponibles para explorar el recorrido. El resumen aparecerá cuando se actualicen sus datos.</p></section>`;
  const boats = selectedIds.map(id=>race.boats.find(b=>b.id===id)).filter(Boolean);
  const summary = race.legSummary;
  const summaries = boats.map(b=>summary.boats.find(s=>s.boatId===b.id));
  const reference = boats.find(b=>b.id===referenceId) ?? boats[0];
  const indices = [...new Set(summaries.flatMap(s=>s?.legs.map(l=>l.leg)??[]))].sort((a,b)=>a-b);
  const tableRow = (label,values,extra='') => `<tr ${extra}><th scope="row">${label}</th>${values.map(v=>`<td>${v}</td>`).join('')}</tr>`;
  return `<section class="leg-summary-panel" aria-labelledby="leg-summary-title">
    <div class="leg-summary-heading"><div><span class="eyebrow">LA REGATA, TRAMO A TRAMO</span><h2 id="leg-summary-title">Resumen por pierna</h2><p>Tiempos de paso y recorrido de los ${boats.length} barcos seleccionados.</p></div><label class="leg-reference">Barco de referencia<select id="leg-reference">${boats.map(b=>`<option value="${h(b.id)}" ${b.id===reference.id?'selected':''}>${h(b.name)}</option>`).join('')}</select></label></div>
    <p class="leg-summary-explanation">La primera pierna empieza en la señal de largada. Las siguientes, en el paso de cada barco por el control. Distancia y velocidad describen únicamente el tramo con GPS disponible.</p>
    <div class="leg-summary-list">${indices.map(index=>{
      const legs = summaries.map(s=>s?.legs[index]);
      const meta = legs.find(Boolean);
      const comparisons = boats.map(b=>compareLeg(summary,b.id,reference.id,index));
      return `<details class="leg-summary-card" ${index===indices[0]?'open':''} data-summary-leg="${index}"><summary><span><strong>Pierna ${index+1}</strong><span class="leg-route">${h(meta.fromLabel)} → ${h(meta.toLabel)}</span></span><span class="leg-summary-preview">${legs.map((l,i)=>`<span style="--boat-color:${boats[i].color}"><i></i>${duration(l?.durationS)}</span>`).join('')}</span></summary>
      <div class="leg-table-scroll" role="region" aria-label="Comparación de la pierna ${index+1}" tabindex="0"><table class="leg-summary-table" style="--summary-boat-count:${boats.length}"><caption class="sr-only">Métricas de la pierna ${index+1}</caption><thead><tr><th scope="col">Métrica</th>${boats.map(b=>`<th scope="col"><span class="leg-boat-name" style="--boat-color:${b.color}">${h(b.name)}</span><small>${h(b.sail)}</small></th>`).join('')}</tr></thead><tbody>
      ${tableRow('Duración',legs.map(l=>duration(l?.durationS)))}
      ${tableRow('Distancia medida',legs.map(l=>finite(l?.distanceM)?`${number(l.distanceM,0)} m`:'—'))}
      ${tableRow('Velocidad media GPS',legs.map(l=>finite(l?.meanSpeedKnots)?`${number(l.meanSpeedKnots,2)} kn`:'—'))}
      ${tableRow('Cobertura GPS',legs.map(l=>finite(l?.coverage)?`${number(Math.min(100,l.coverage*100),1)} %<small>${duration(l.observedS)} medidos</small>`:'—'))}
      ${tableRow('Puesto al pasar el control',legs.map(l=>finite(l?.passageRank)?`${l.passageRank} / ${l.rankedBoats}<small>pasos registrados</small>`:'—'))}
      ${tableRow(`Diferencia con ${h(reference.name)}`,comparisons.map(c=>gap(c.gapS)),'class="leg-comparison-start"')}
      ${tableRow('Cambio durante la pierna',comparisons.map(c=>change(c.changeS)))}
      ${tableRow('Diferencia con el primero',legs.map(l=>gap(l?.leaderGapS)),'class="leg-comparison-start"')}
      ${tableRow('Cambio respecto del primero',legs.map(l=>change(l?.leaderGapChangeS)))}
      ${tableRow('Revisar recorrido',boats.map((b,i)=>`<button class="button button-small" data-leg-replay="${index}" data-replay-boat="${h(b.id)}" ${legReplayTime(race,b.id,index)==null?'disabled title="Sin tramo completo o GPS visible para abrir el replay"':''}>Ver pierna ${index+1}</button>${!legs[i]||['invalid_passages','missing_passage'].includes(legs[i].status)?'<small>Pasos faltantes o inconsistentes</small>':''}`))}
      </tbody></table></div></details>`;
    }).join('') || '<p>No hay piernas registradas para los barcos seleccionados.</p>'}</div>
    <div class="leg-summary-notes"><p><strong>Cómo leer las diferencias:</strong> + significa que pasó después; −, antes. «Recuperó» indica que redujo la diferencia durante la pierna. El primero puede ser un barco distinto en cada control.</p><p>Los puestos comparan pasos registrados de la misma clase, con empates si coinciden los tiempos. No incluyen penalizaciones ni equivalen a resultados oficiales. Si faltan barcos, la población indicada puede cambiar.</p><p>La cobertura es el tiempo con GPS utilizable dividido por la duración de la pierna. No se unen huecos mayores a 10 segundos ni cambios de segmento. La velocidad media es distancia medida / tiempo cubierto; no representa todo el tramo cuando la cobertura es parcial.</p></div>
  </section>`;
}
