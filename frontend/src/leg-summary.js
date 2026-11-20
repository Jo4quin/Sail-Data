const finite = value => typeof value === 'number' && Number.isFinite(value);

export function validateLegSummary(value) {
  if (value == null) return null;
  const fail = () => { throw new Error('Resumen por pierna inválido.'); };
  if (value.version !== 'leg-summary-1' || value.firstLegStart !== 'gun' || value.maxGpsGapS !== 10 || !Array.isArray(value.boats) || value.boats.length > 1000) fail();
  const ids = new Set();
  const boats = value.boats.map(boat => {
    if (typeof boat.boatId !== 'string' || !boat.boatId || ids.has(boat.boatId) || typeof boat.classId !== 'string' || !Array.isArray(boat.legs) || boat.legs.length > 100) fail();
    ids.add(boat.boatId);
    const legs = boat.legs.map((leg, index) => {
      if (leg.leg !== index || !['complete','partial_gps','missing_passage','invalid_passages'].includes(leg.status)) fail();
      const result = {leg:index,status:leg.status,fromLabel:String(leg.fromLabel??'').slice(0,100),toLabel:String(leg.toLabel??'').slice(0,100)};
      for (const key of ['startMs','endMs','durationS','observedS','coverage','distanceM','meanSpeedKnots','passageRank','rankedBoats','leaderGapS','leaderGapChangeS']) {
        if (leg[key] != null && !finite(leg[key])) fail();
        result[key] = leg[key] ?? null;
      }
      for (const key of ['durationS','observedS','coverage','distanceM','meanSpeedKnots','rankedBoats','leaderGapS']) if (result[key] != null && result[key] < 0) fail();
      for (const key of ['startMs','endMs']) if (result[key] != null && (!Number.isSafeInteger(result[key]) || Math.abs(result[key]) > 8640000000000000)) fail();
      if (!finite(result.observedS) || !Number.isInteger(result.rankedBoats) || result.rankedBoats > value.boats.length) fail();
      if (result.passageRank != null && (!Number.isInteger(result.passageRank) || result.passageRank < 1 || result.passageRank > result.rankedBoats || result.endMs == null)) fail();
      if (result.durationS != null) {
        if (result.startMs == null || result.endMs == null || result.durationS <= 0 || Math.abs(result.durationS-(result.endMs-result.startMs)/1000)>1e-6 || result.observedS > result.durationS+1e-6 || result.coverage == null || Math.abs(result.coverage-result.observedS/result.durationS)>1e-6) fail();
      } else if (result.coverage != null || result.observedS !== 0 || result.distanceM != null || result.meanSpeedKnots != null || result.leaderGapChangeS != null) fail();
      if (result.observedS > 0) {
        if (result.distanceM == null || result.meanSpeedKnots == null || Math.abs(result.meanSpeedKnots-result.distanceM/result.observedS*3600/1852)>1e-6) fail();
      } else if (result.distanceM != null || result.meanSpeedKnots != null) fail();
      return result;
    });
    return {boatId:boat.boatId,classId:boat.classId,legs};
  });
  return {version:value.version,firstLegStart:value.firstLegStart,maxGpsGapS:value.maxGpsGapS,boats};
}

export function compareLeg(summary, boatId, referenceId, legIndex) {
  const boat = summary?.boats.find(b=>b.boatId===boatId);
  const reference = summary?.boats.find(b=>b.boatId===referenceId);
  const leg = boat?.legs[legIndex], other = reference?.legs[legIndex];
  if (!leg || !other || boat.classId !== reference.classId) return {gapS:null,changeS:null};
  const gapS = finite(leg.endMs) && finite(other.endMs) ? (leg.endMs-other.endMs)/1000 : null;
  const changeS = gapS != null && finite(leg.durationS) && finite(other.durationS) ? leg.durationS-other.durationS : null;
  return {gapS,changeS};
}

export function legReplayTime(race, boatId, legIndex) {
  const leg = race.legSummary?.boats.find(b=>b.boatId===boatId)?.legs[legIndex];
  const origin = Date.parse(race.startUtc);
  if (!leg || !finite(leg.startMs) || !finite(leg.endMs) || !Number.isFinite(origin)) return null;
  const points = race.boats.find(b=>b.id===boatId)?.points.filter(p=>p.leg===legIndex) ?? [];
  if (!points.length) return null;
  return Math.max(points[0].t, (leg.startMs-origin)/1000, 0);
}

export function legSummaryCsv(race, selectedIds, referenceId) {
  const cell = value => {
    let text=String(value??'');
    if(typeof value==='string' && /^[\s]*[=+@\-]/.test(text))text=`'${text}`;
    return `"${text.replaceAll('"','""')}"`;
  };
  const rows=[['regata','barco','vela','pierna','desde','hasta','inicio_utc','paso_utc','duracion_s','distancia_medida_m','velocidad_media_gps_kn','tiempo_cubierto_s','cobertura_porcentaje','puesto_paso','pasos_registrados','barco_referencia','diferencia_referencia_s','cambio_diferencia_referencia_s','diferencia_primero_s','cambio_diferencia_primero_s','estado']];
  const reference=race.boats.find(b=>b.id===referenceId);
  for(const id of selectedIds){
    const boat=race.boats.find(b=>b.id===id);
    if(!boat)continue;
    for(const leg of race.legSummary?.boats.find(b=>b.boatId===id)?.legs??[]){
      const comparison=compareLeg(race.legSummary,id,referenceId,leg.leg);
      rows.push([race.name,boat.name,boat.sail,leg.leg+1,leg.fromLabel,leg.toLabel,finite(leg.startMs)?new Date(leg.startMs).toISOString():null,finite(leg.endMs)?new Date(leg.endMs).toISOString():null,leg.durationS,leg.distanceM,leg.meanSpeedKnots,leg.observedS,finite(leg.coverage)?leg.coverage*100:null,leg.passageRank,leg.rankedBoats,reference?.name,comparison.gapS,comparison.changeS,leg.leaderGapS,leg.leaderGapChangeS,leg.status]);
    }
  }
  return '\uFEFF'+rows.map(row=>row.map(cell).join(',')).join('\r\n');
}
