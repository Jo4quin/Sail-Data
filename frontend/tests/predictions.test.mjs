import test from 'node:test';
import assert from 'node:assert/strict';
import { loadCatalogRace } from '../src/session.js';
import { segmentAssessment, validatePredictions } from '../src/predictions.js';

const points=[
  {t:0,x:0,y:0,leg:0},
  {t:30,x:1,y:1,leg:0,timestampMs:31000,gainStartMs:1000,gainEndMs:31000,gainM:0,gainStatus:'computed'},
  {t:35,x:2,y:2,leg:0},
  {t:40,x:3,y:3,leg:1},
];
const race={id:'a',source:{kind:'local'},analysis:{version:'backend-fleet-30s-v1'},boats:[{id:'boat',points}]};
const data={schemaVersion:1,raceId:'a',modelId:'b'.repeat(64),horizonSeconds:30,boats:{boat:{31000:-1.55}}};

test('the debrief compares the closed window and never extrapolates across a leg boundary',()=>{
  const predictions=validatePredictions(data,race);
  const score=seconds=>segmentAssessment(predictions,race.boats[0],seconds);
  assert.equal(score(0),null);
  assert.deepEqual(score(30),{start:0,end:30,observed:0,expected:-1.55,difference:1.6});
  assert.deepEqual(score(37),score(30));
  assert.equal(score(40),null);
  assert.throws(()=>validatePredictions({...data,boats:{boat:{30000:1}}},race),/Ventana/);
});

test('catalog replay loads published estimates and opens even if their request fails',async()=>{
  const catalog={generation:'123',races:[{id:'a',status:'analysis_ready'}]};
  const response={ok:true,headers:new Headers({'X-Sail-Predictions':'1'}),json:async()=>({schemaVersion:1,races:[race]})};
  let fail=false;
  const fetcher=async url=>{
    if (url==='./api/races/a?generation=123') return response;
    assert.equal(url,'./api/predictions/a?generation=123');
    if (fail) throw new Error('Unavailable');
    return {ok:true,json:async()=>data};
  };
  const {races:[ready]}=await loadCatalogRace(catalog,'a',fetcher);
  assert.equal(segmentAssessment(ready.predictions,ready.boats[0],30).expected,-1.55);
  fail=true;
  const {races:[fallback]}=await loadCatalogRace(catalog,'a',fetcher);
  assert.equal(fallback.predictions,undefined);
  assert.equal(fallback.boats[0].points[1].gainM,0);
});
