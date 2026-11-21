export const maneuverLabels={tack:'Virada',gybe:'Trasluchada',unclassified:'Giro sin clasificar'};
const finite=v=>typeof v==='number'&&Number.isFinite(v);
export const median=values=>{const v=values.filter(finite).sort((a,b)=>a-b),i=Math.floor(v.length/2);return v.length?(v.length%2?v[i]:(v[i-1]+v[i])/2):null;};

export function validateManeuvers(data,raceId){
  const fail=()=>{throw new Error('El análisis de maniobras no es válido.');};
  if(!data||data.version!=='maneuvers-1'||data.raceId!==raceId||!Array.isArray(data.boats)||data.boats.length>1000||!Array.isArray(data.events)||data.events.length>100000||!Array.isArray(data.marks)||data.marks.length>100000||!finite(data.durationS)||data.durationS<0||data.durationS>86400)fail();
  const ids=new Set(),events=new Set();
  const time=v=>{if(!finite(v)||v<0||v>86400)fail();};
  for(const b of data.boats){if(typeof b.id!=='string'||!b.id||ids.has(b.id)||typeof b.name!=='string'||typeof b.classId!=='string')fail();ids.add(b.id);}
  for(const e of data.events){
    if(!ids.has(e.boatId)||typeof e.id!=='string'||events.has(e.id)||!Object.hasOwn(maneuverLabels,e.type)||!Number.isInteger(e.leg)||e.leg<0||!Array.isArray(e.comparisons)||e.comparisons.length>data.boats.length)fail();events.add(e.id);
    time(e.start);time(e.end);if(e.end<=e.start)fail();
    for(const k of ['entryKnots','minimumKnots','exitKnots','recoveryS','recoveryEndS','recoveryLimitS'])if(e[k]!=null&&(!finite(e[k])||e[k]<0))fail();
    if(!['recovered','not_recovered','insufficient_data'].includes(e.recoveryStatus)||!e.wind||e.wind.fromDeg!=null&&(!finite(e.wind.fromDeg)||e.wind.fromDeg<0||e.wind.fromDeg>=360))fail();
    if(e.recoveryStatus==='recovered'&&(e.recoveryEndS==null||e.recoveryS==null||Math.abs(e.recoveryEndS-e.start-e.recoveryS)>1e-6||e.recoveryEndS<e.end))fail();
    const peers=new Set();
    for(const c of e.comparisons){if(!ids.has(c.boatId)||c.boatId===e.boatId||peers.has(c.boatId))fail();peers.add(c.boatId);for(const k of ['startSeparationM','gain30M','gainRecoveryM'])if(c[k]!=null&&!finite(c[k]))fail();if(c.startSeparationM!=null&&c.startSeparationM<0)fail();}
  }
  const marks=new Set();
  for(const m of data.marks){
    if(!ids.has(m.boatId)||typeof m.id!=='string'||marks.has(m.id)||!Number.isInteger(m.sequence)||m.sequence<1||typeof m.label!=='string'||!Array.isArray(m.speeds)||m.speeds.length>10000)fail();marks.add(m.id);time(m.time);
    let end=-Infinity;
    for(const row of m.speeds){if(!Array.isArray(row)||row.length!==3||!row.every(finite)||row[1]<=row[0]||row[0]<end-1e-6||row[2]<0)fail();end=row[1];}
  }
  return data;
}

export function speedWindow(mark,start,end){
  let covered=0,total=0;
  for(const [a,b,speed] of mark.speeds){const dt=Math.max(0,Math.min(b,end)-Math.max(a,start));covered+=dt;total+=dt*speed;}
  return {value:covered>=end-start-1e-6&&covered>0?total/covered:null,coverage:Math.min(1,covered/(end-start))};
}

export function markSpeeds(mark,seconds){return {entry:speedWindow(mark,-seconds,0),exit:speedWindow(mark,0,seconds)};}
export function percentDifference(value,reference){return finite(value)&&finite(reference)&&reference>0?(value-reference)/reference*100:null;}

export function markComparisons(data,mark,settings,selected){
  const own=data.boats.find(b=>b.id===mark.boatId);
  const sameClass=new Set(data.boats.filter(b=>b.classId===own.classId).map(b=>b.id));
  const passes=data.marks.filter(m=>m.sequence===mark.sequence&&sameClass.has(m.boatId)).sort((a,b)=>a.time-b.time||a.boatId.localeCompare(b.boatId));
  const index=passes.findIndex(m=>m.id===mark.id),n=settings.markNeighbors;
  const close=[...passes.slice(Math.max(0,index-n),index),...passes.slice(index+1,index+1+n)];
  const summarize=group=>{
    const values=group.map(m=>markSpeeds(m,settings.markWindowS));
    const mean=key=>{const valid=values.map(v=>v[key].value).filter(finite);return {value:valid.length?valid.reduce((a,b)=>a+b,0)/valid.length:null,count:valid.length,total:group.length};};
    return {entry:mean('entry'),exit:mean('exit'),boatIds:group.map(m=>m.boatId)};
  };
  return {own:markSpeeds(mark,settings.markWindowS),fleet:summarize(passes),near:summarize(close),selected:selected.filter(id=>id!==mark.boatId).map(id=>({boatId:id,...summarize(passes.filter(m=>m.boatId===id))}))};
}

export function nearbyGains(event,count){
  const peers=event.comparisons.filter(c=>finite(c.startSeparationM)).sort((a,b)=>a.startSeparationM-b.startSeparationM||a.boatId.localeCompare(b.boatId)).slice(0,count);
  const value=field=>peers.length&&peers.every(c=>finite(c[field]))?median(peers.map(c=>c[field])):null;
  return {count:peers.length,boatIds:peers.map(c=>c.boatId),gain30M:value('gain30M'),gainRecoveryM:value('gainRecoveryM')};
}

export function filteredEvents(data,review,filter,selected){
  return data.events.filter(e=>(filter.boat==='selected'?selected.includes(e.boatId):e.boatId===filter.boat)&&(filter.leg==='all'||e.leg===Number(filter.leg))&&(filter.type==='all'||e.type===filter.type)).filter(e=>{
    const status=review.decisions[e.id]?.status??'pending';
    return filter.status==='active'?status!=='discarded':status===filter.status;
  });
}
