import { test, expect } from '@playwright/test';
import { readFile, unlink } from 'node:fs/promises';
import { resolve } from 'node:path';
import { segmentAssessment, validatePredictions } from '../src/predictions.js';
import { number, validateSession } from '../src/domain.js';

test('prepared predictions reach the real replay and model monitor',async({page,request})=>{
  const catalog=await (await request.get('/api/catalog')).json();
  expect(catalog.predictor?.current).toBe(true);
  expect(catalog.predictor?.failedAt).toBeNull();
  expect(catalog.predictor?.modelName).toBe('gradient_boosting');
  const entry=catalog.races.find(r=>catalog.predictor.races[r.id]?.predicted>0);
  expect(entry,'Real reproduction must include at least one predicted window').toBeTruthy();
  const response=await request.get(`/api/races/${entry.id}?generation=${catalog.generation}`);
  expect(response.headers()['x-sail-predictions']).toBe('1');
  const race=validateSession(await response.json()).races[0];
  const predictionResponse=await request.get(`/api/predictions/${entry.id}?generation=${catalog.generation}`);
  expect(predictionResponse.ok()).toBe(true);
  const predictions=validatePredictions(await predictionResponse.json(),race);
  let selected;
  for(const boat of race.boats){
    for(const point of boat.points){
      const score=segmentAssessment(predictions,boat,point.t);
      if(score){selected={boat,time:point.t,score};break;}
    }
    if(selected)break;
  }
  expect(selected,'A published window must be selectable in the replay').toBeTruthy();
  await page.goto('/');
  await page.getByText('Estado del modelo',{exact:false}).click();
  await expect(page.locator('.predictor-status')).toContainText(catalog.predictor.modelId.slice(0,12));
  await expect(page.locator('.predictor-status')).toContainText('Gradient boosting con GPS y viento');
  await page.locator(`[data-race="${entry.id}"]`).click();
  await page.locator(`#boat-list [data-boat="${selected.boat.id}"]`).click();
  await page.locator('#timeline').fill(String(selected.time));
  const metres=value=>number(Math.abs(value)<0.05?0:value);
  await expect(page.getByRole('region',{name:'Evaluación del tramo'})).toContainText(
    `Ganancia observada ${metres(selected.score.observed)} m · estimada ${metres(selected.score.expected)} m`
  );
});

test('clean clone serves real telemetry, legs, maneuvers and persistent review',async({page})=>{
  const local=resolve(process.env.SAIL_DATA_DIR||'.local');
  const catalog=JSON.parse(await readFile(resolve(local,'catalog.json'),'utf8'));
  const reviewFile=resolve(local,'reviews',`${catalog.defaultRaceId}.json`);
  // Never modify a user's existing review. This test requires a fresh dataset.
  await expect(readFile(reviewFile)).rejects.toMatchObject({code:'ENOENT'});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  try{
    await page.goto('/');
    await expect(page.locator('.race-card')).toHaveCount(catalog.activeRaceCount);
    await page.locator(`[data-race="${catalog.defaultRaceId}"]`).click();
    await expect(page.locator('#course-map svg')).toBeVisible();
    await page.getByRole('tab',{name:'Resumen por pierna',exact:true}).click();
    await expect(page.locator('.leg-summary-card').first()).toBeVisible();
    await page.getByRole('tab',{name:'Maniobras',exact:true}).click();
    const card=page.locator('.maneuver-card').first();
    await expect(card).toBeVisible();
    const eventId=await card.getAttribute('data-m-card');
    await page.getByLabel('Tu nombre',{exact:true}).fill('Prueba de reproducción');
    await card.getByRole('button',{name:'Confirmar',exact:true}).click();
    await expect(card.locator('.review-status')).toHaveText('Confirmada');
    await page.reload();
    await page.getByRole('button',{name:'Analizar regata',exact:true}).click();
    await page.getByRole('tab',{name:'Maniobras',exact:true}).click();
    const saved=page.locator(`[data-m-card="${eventId}"]`);
    await expect(saved.locator('.review-status')).toHaveText('Confirmada');
    await saved.getByRole('button',{name:'Ver en replay',exact:true}).click();
    await expect(page.locator('.review-replay-actions')).toContainText('Intervalo');
    expect(errors).toEqual([]);
  }finally{
    await unlink(reviewFile).catch(e=>{if(e.code!=='ENOENT')throw e;});
  }
});
