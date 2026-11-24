import { finite, sampleAt } from './domain.js';

export function validatePredictions(data,race) {
  if (data?.schemaVersion!==1 || data.raceId!==race.id || data.horizonSeconds!==30 ||
      !/^[a-f0-9]{64}$/.test(data.modelId) || !data.boats || typeof data.boats!=='object' ||
      Array.isArray(data.boats)) throw new Error('Estimaciones incompatibles con la regata.');
  const boats=new Map(race.boats.map(boat=>[boat.id,boat]));
  const byBoat=new Map();
  for (const [id,values] of Object.entries(data.boats)) {
    if (!boats.has(id) || !values || typeof values!=='object' || Array.isArray(values)) {
      throw new Error('Barco inválido en las estimaciones.');
    }
    const points=new Map(boats.get(id).points.filter(p=>p.leg===0&&p.gainStatus==='computed').map(p=>[p.gainEndMs,p]));
    const estimates=new Map();
    for (const [time,value] of Object.entries(values)) {
      const end=Number(time),point=points.get(end);
      if (!Number.isSafeInteger(end) || !point || !finite(value) || !finite(point.gainM)) {
        throw new Error('Ventana inválida en las estimaciones.');
      }
      estimates.set(end,value);
    }
    byBoat.set(id,estimates);
  }
  return {modelId:data.modelId,horizonSeconds:data.horizonSeconds,byBoat};
}

export function segmentAssessment(predictions,boat,seconds) {
  const current=sampleAt(boat,seconds);
  if (!predictions || current?.leg!==0) return null;
  const horizon=predictions.horizonSeconds;
  const end=Math.floor(seconds/horizon)*horizon;
  const point=sampleAt(boat,end,0);
  if (!point || point.segmentId!==current.segmentId) return null;
  const expected=predictions.byBoat.get(boat.id)?.get(point?.gainEndMs);
  if (!finite(expected)) return null;
  const gap=point.gainM-expected;
  const magnitude=Math.round(Math.abs(gap)*10)/10;
  const difference=magnitude===0?0:Math.sign(gap)*magnitude;
  return {start:end-horizon,end,observed:point.gainM,expected,difference};
}
