import { test } from 'node:test';
import assert from 'node:assert/strict';
import { validateSession } from '../src/domain.js';
import { compareLeg, legReplayTime, legSummaryCsv } from '../src/leg-summary.js';
import { legSummaryHtml } from '../src/leg-summary-view.js';
import { summarySession } from './fixtures/leg-summary.mjs';

test('summary survives normalization, with both references and correct gain sign',()=>{
  const race=validateSession(summarySession()).races[0];
  assert.deepEqual(compareLeg(race.legSummary,'b','a',0),{gapS:2,changeS:2});
  assert.deepEqual(compareLeg(race.legSummary,'b','a',1),{gapS:-1,changeS:-3});
  assert.deepEqual(compareLeg(race.legSummary,'a','b',1),{gapS:1,changeS:3});
  assert.equal(race.legSummary.boats[1].legs[1].leaderGapChangeS,-2);
  assert.equal(legReplayTime(race,'b',1),12);
  const html=legSummaryHtml(race,['a','b'],'a');
  assert.match(html,/Recuperó 3,0 s/);
  assert.match(html,/80,0 %/);
});

test('missing steps and different classes cannot create comparisons',()=>{
  const summary=summarySession().races[0].legSummary;
  summary.boats[1].legs[1].endMs=null;
  assert.equal(compareLeg(summary,'b','a',1).gapS,null);
  summary.boats[1].classId='other';
  assert.deepEqual(compareLeg(summary,'b','a',0),{gapS:null,changeS:null});
});

test('legacy sessions remain usable and do not fabricate a summary from display points',()=>{
  const session=summarySession();delete session.races[0].legSummary;
  const race=validateSession(session).races[0];
  assert.equal(race.legSummary,null);
  assert.equal(legReplayTime(race,'a',0),null);
  assert.match(legSummaryHtml(race,['a'],'a'),/todavía no incluye/);
});

test('summary rejects inconsistent timing, coverage, rank and speed',()=>{
  for(const [field,value] of [['durationS',999],['coverage',1.5],['passageRank',3],['meanSpeedKnots',100]]) {
    const session=summarySession();session.races[0].legSummary.boats[0].legs[0][field]=value;
    assert.throws(()=>validateSession(session),/Resumen por pierna inválido/);
  }
});

test('summary labels and boat names are escaped, and replay needs a visible leg',()=>{
  const session=summarySession();session.races[0].boats[0].name='<script>bad</script>';
  const race=validateSession(session).races[0];
  assert.ok(!legSummaryHtml(race,['a'],'a').includes('<script>'));
  race.boats[0].points.forEach(p=>p.leg=null);
  assert.equal(legReplayTime(race,'a',0),null);
});

test('CSV exports per-leg values, selected reference, blanks and safe text',()=>{
  const race=validateSession(summarySession()).races[0];
  race.boats[1].name='=unsafe';
  const csv=legSummaryCsv(race,['b'],'a');
  assert.equal(csv.split('\r\n').length,3);
  assert.match(csv,/duracion_s/);
  assert.match(csv,/"'=unsafe"/);
  assert.match(csv,/"Barco A","-1","-3","0","-2"/);
  race.legSummary.boats[1].legs[1].endMs=null;
  assert.ok(!legSummaryCsv(race,['b'],'a').includes('1970-01-01'));
});
