import test from 'node:test';
import assert from 'node:assert/strict';
import { loadConnectedSession } from '../src/session.js';
import { sampleAt, validateSession, controlsAt, windAt } from '../src/domain.js';
import { chartSvg, mapSvg } from '../src/visuals.js';

const input = () => ({ schemaVersion:1, races:[{id:'real',source:{kind:'local'},boats:[{id:'a',points:[
  {t:0,x:0,y:0,speedKnots:0,segmentId:0,sourceRecord:100},
  {t:5,x:5,y:5,speedKnots:null,segmentId:0},
  {t:10,x:10,y:10,speedKnots:4,segmentId:1,breakBefore:true},
  {t:15,x:15,y:15,speedKnots:5,segmentId:1},
]}]}] });

test('failed connection never falls back to demo',async()=>{
  await assert.rejects(loadConnectedSession(async()=>({status:404})),/npm run connect/);
  await assert.rejects(loadConnectedSession(async()=>{throw new Error('offline')}),/offline/);
  const demo=input();demo.races[0].source.kind='demo';
  await assert.rejects(loadConnectedSession(async()=>({ok:true,json:async()=>demo})),/datos reales/);
});
test('real session preserves zero, missing metrics and provenance',async()=>{
  const session=await loadConnectedSession(async()=>({ok:true,json:async()=>input()}));
  const r=session.races[0],points=r.boats[0].points;
  assert.equal(points[0].speedKnots,0);assert.equal(points[1].speedKnots,null);
  assert.equal(points[0].sourceRecord,100);assert.equal(points[0].gainM,null);
  assert.equal(r.wind,null);assert.equal(points[2].breakBefore,true);
});
test('replay never takes future or stale positions',()=>{
  const b=validateSession(input()).races[0].boats[0];
  assert.equal(sampleAt(b,-1),null);assert.equal(sampleAt(b,4).t,0);
  assert.equal(sampleAt(b,26),null);
});
test('map and chart break at segment changes; missing metrics do not become zero',()=>{
  const r=validateSession(input()).races[0];
  const chart=chartSvg(r,['a'],15);
  const path=chart.match(/<path d="([^"]*)" fill="none" stroke="#137a69"/)[1];
  assert.equal((path.match(/M/g)||[]).length,2);
  const map=mapSvg(r,{leg:'all',zoom:1,time:15,selected:['a'],boatId:'a',showFleet:true,colorMode:'boat'});
  const tracks=[...map.matchAll(/<path d="([^"]*)" fill="none" stroke="#137a69"/g)];
  assert.equal(tracks.length,2);for(const track of tracks)assert.equal((track[1].match(/M/g)||[]).length,2);
  assert.match(chartSvg(r,['a'],15,'gain'),/Todavía no hay ganancias/);
});

test('confirmed legs omit post-race tracking from chart scale and map framing',()=>{
  const raw=input();
  raw.races[0].boats[0].points.forEach((p,i)=>p.leg=i<3?0:null);
  raw.races[0].boats[0].points[3].x=100000;
  const r=validateSession(raw).races[0];
  const chart=chartSvg(r,['a'],5,'speed','confirmed');
  assert.match(chart,/data-start="0" data-end="10"/);
  const map=mapSvg(r,{leg:'confirmed',zoom:1,time:5,selected:['a'],boatId:'a',showFleet:true,colorMode:'boat'});
  // The first (0,0) point stays near the centre, not pushed off-screen by the excluded point.
  assert.match(map,/M440\.0,290\.0/);
});

test('real control positions and experimental wind keep their time and uncertainty',()=>{
  const raw=input();raw.races[0].controls=[{id:'m',label:'1',positions:[{t:10,x:10,y:10,endpoints:[]}]}];
  raw.races[0].windEstimates=[{t:10,leg:0,axisDeg:30,spreadDeg:8,boatCount:5,sampleCount:25,directionValidated:true}];
  const r=validateSession(raw).races[0];
  assert.equal(controlsAt(r,5).length,0);assert.equal(controlsAt(r,10).length,1);assert.equal(controlsAt(r,16).length,0);
  assert.equal(windAt(r,5,0),null);assert.equal(windAt(r,10,1),null);assert.equal(windAt(r,41,0),null);
  assert.equal(windAt(r,10,0).directionValidated,false);
  assert.equal(windAt(r,10,0).status,'experimental');
});
