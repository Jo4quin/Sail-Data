import test from 'node:test';
import assert from 'node:assert/strict';
import { markSpeeds, markComparisons, nearbyGains, filteredEvents, percentDifference } from '../src/maneuvers.js';
import { defaultReview, validateReview } from '../src/review.js';

test('mark windows weight elapsed time, reject gaps and respond to window changes',()=>{
  const mark={speeds:[[-10,-5,2],[-5,-2,4],[-2,0,6],[0,3,5],[4,10,7]]};
  assert.equal(markSpeeds(mark,5).entry.value,4.8);
  assert.equal(markSpeeds(mark,10).entry.value,3.4);
  assert.deepEqual(markSpeeds(mark,5).exit,{value:null,coverage:.8});
  assert.equal(percentDifference(6,4),50);
  assert.equal(percentDifference(6,0),null);
});

test('mark peers use the same class and control, retaining nearest missing GPS',()=>{
  const ids=['a','b','c','d','other'];
  const data={boats:ids.map(id=>({id,classId:id==='other'?'x':'c'})),marks:ids.map((id,i)=>({id,boatId:id,sequence:1,time:i*10,speeds:id==='b'?[]:[[-10,10,i+1]]}))};
  data.marks.push({id:'wrong-control',boatId:'a',sequence:2,time:20,speeds:[[-10,10,100]]});
  const result=markComparisons(data,data.marks[2],{markWindowS:5,markNeighbors:1},['a','c','other']);
  assert.deepEqual(result.near.boatIds,['b','d']);
  assert.deepEqual(result.near.entry,{value:4,count:1,total:2});
  assert.deepEqual(result.fleet.entry,{value:8/3,count:3,total:4});
  assert.equal(result.selected[0].entry.value,1);
  assert.equal(result.selected[1].entry.value,null);
});

test('gain cohorts stay fixed across horizons and do not replace missing peers',()=>{
  const comparisons=[{boatId:'a',startSeparationM:1,gain30M:4,gainRecoveryM:null},{boatId:'b',startSeparationM:2,gain30M:-2,gainRecoveryM:10},{boatId:'c',startSeparationM:3,gain30M:100,gainRecoveryM:100}];
  assert.deepEqual(nearbyGains({comparisons},2),{count:2,boatIds:['a','b'],gain30M:1,gainRecoveryM:null});
});

test('review filters exclude discarded events while permitting both reviewer roles',()=>{
  const review=defaultReview();
  review.decisions.x={status:'discarded',author:'Ana',role:'sailor',updatedAt:new Date().toISOString()};
  assert.equal(validateReview(review).decisions.x.role,'sailor');
  const data={events:[{id:'x',boatId:'a',leg:0,type:'tack'},{id:'y',boatId:'a',leg:0,type:'gybe'}]};
  const filter={boat:'selected',leg:'all',type:'all',status:'active'};
  assert.deepEqual(filteredEvents(data,review,filter,['a']).map(e=>e.id),['y']);
  assert.deepEqual(filteredEvents(data,review,{...filter,status:'discarded'},['a']).map(e=>e.id),['x']);
  assert.throws(()=>validateReview({...review,settings:{...review.settings,markWindowS:0}}));
  assert.throws(()=>validateReview({...review,decisions:JSON.parse('{"__proto__":{}}')}));
});
