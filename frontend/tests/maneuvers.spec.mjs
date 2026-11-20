import { test, expect } from '@playwright/test';
import { maneuverFixture } from './fixtures/maneuvers.mjs';
import { defaultReview } from '../src/review.js';
import { existsSync, readFileSync } from 'node:fs';

async function setup(page){
  const fixture=maneuverFixture(),state={review:defaultReview(),fail:false};
  await page.route('**/api/catalog',r=>r.fulfill({json:fixture.catalog}));
  await page.route('**/api/races/*',r=>r.fulfill({json:fixture.session}));
  await page.route('**/api/maneuvers/*',r=>r.fulfill({json:fixture.data}));
  await page.route('**/api/reviews/*',r=>{
    if(r.request().method()==='PUT'){
      if(state.fail)return r.fulfill({status:503,json:{}});
      const next=r.request().postDataJSON();
      if(next.revision!==state.review.revision)return r.fulfill({status:409,json:{}});
      state.review={...next,revision:next.revision+1};
    }
    return r.fulfill({json:state.review});
  });
  await page.goto('/');
  await page.getByRole('button',{name:'Analizar regata',exact:true}).click();
  await page.getByRole('tab',{name:'Maniobras',exact:true}).click();
  await expect(page.locator('.maneuver-card')).toHaveCount(2);
  return state;
}

test('reviewers confirm/discard, change mark parameters and retain them after reload',async({page})=>{
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await setup(page);
  await page.getByLabel('Tu nombre',{exact:true}).fill('Ana');
  await page.getByLabel('Rol',{exact:true}).selectOption('sailor');
  const first=page.locator('[data-m-card="v1:a:1000"]');
  await first.getByRole('button',{name:'Confirmar',exact:true}).click();
  await expect(first.locator('.review-status')).toHaveText('Confirmada');
  await first.getByRole('button',{name:'Descartar',exact:true}).click();
  await expect(page.locator('.maneuver-card')).toHaveCount(1);
  await expect(page.locator('.maneuver-stats')).toContainText('0 viradas');
  await page.locator('[data-m-filter="status"]').selectOption('discarded');
  await expect(first).toBeVisible();
  await first.getByRole('button',{name:'Dejar pendiente',exact:true}).click();
  await page.locator('[data-m-filter="status"]').selectOption('active');
  await page.getByRole('tab',{name:'Pasos de boya',exact:true}).click();
  await expect(page.locator('[data-m-card="mark:a:1"] .maneuver-metrics')).toContainText('4,00 kn');
  await page.locator('.maneuver-settings summary').click();
  await page.getByLabel('Ventana antes/después de boya (s)',{exact:true}).fill('10');
  await page.getByLabel('Pasos anteriores y posteriores',{exact:true}).fill('1');
  await page.getByRole('button',{name:'Guardar parámetros',exact:true}).click();
  await expect(page.locator('[data-m-card="mark:a:1"] .maneuver-metrics')).toContainText('3,00 kn');
  await page.reload();
  await page.getByRole('button',{name:'Analizar regata',exact:true}).click();
  await page.getByRole('tab',{name:'Maniobras',exact:true}).click();
  await page.getByRole('tab',{name:'Pasos de boya',exact:true}).click();
  await expect(page.locator('[data-m-card="mark:a:1"] .maneuver-metrics')).toContainText('3,00 kn');
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.locator('[data-m-card="mark:a:1"] summary').click();
  await page.screenshot({path:'.local/maneuvers-mobile.png',fullPage:true,animations:'disabled'});
  expect(errors).toEqual([]);
});

test('notes preserve failed drafts, support replies and reopen exact replay intervals',async({page})=>{
  const state=await setup(page),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.getByLabel('Tu nombre',{exact:true}).fill('Entrenadora');
  await page.locator('[data-m-card="v1:a:1000"]').getByRole('button',{name:'Señalar para revisar',exact:true}).click();
  const form=page.locator('[data-m-form="note"]');
  await form.getByLabel('Desde (mm:ss)',{exact:true}).fill('00:05');
  await form.getByLabel('Hasta (mm:ss)',{exact:true}).fill('00:12');
  await form.getByLabel('Destinatarios (separados por coma)',{exact:true}).fill('Juan, María');
  await form.getByLabel('Observación',{exact:true}).fill('Revisá la salida de esta virada.');
  state.fail=true;
  await form.getByRole('button',{name:'Guardar señalamiento',exact:true}).click();
  await expect(page.locator('.maneuver-message')).toContainText('No se pudo guardar');
  await expect(form.getByLabel('Observación',{exact:true})).toHaveValue('Revisá la salida de esta virada.');
  state.fail=false;
  await form.getByRole('button',{name:'Guardar señalamiento',exact:true}).click();
  await expect(page.locator('.review-note')).toHaveCount(1);
  await expect(page.locator('.review-note')).toContainText('Para: Juan, María');
  await page.getByLabel('Tu nombre',{exact:true}).fill('Juan');
  await page.getByLabel('Rol',{exact:true}).selectOption('sailor');
  await page.locator('.review-note').getByLabel('Responder',{exact:true}).fill('Lo revisé, salí lento.');
  await page.getByRole('button',{name:'Guardar respuesta',exact:true}).click();
  await expect(page.locator('.review-note blockquote')).toContainText('Lo revisé, salí lento.');
  await page.getByRole('button',{name:'Marcar revisado',exact:true}).click();
  await expect(page.locator('.review-note .review-status')).toHaveText('Revisado');
  await page.getByRole('button',{name:'Ver intervalo',exact:true}).click();
  await expect(page.locator('#timeline')).toHaveValue('5');
  await expect(page.locator('#timeline')).toHaveAttribute('max','12');
  await page.getByRole('button',{name:'Marcar para revisar',exact:true}).click();
  await expect(form.getByLabel('Desde (mm:ss)',{exact:true})).toHaveValue('00:05');
  await page.reload();
  await page.getByRole('button',{name:'Analizar regata',exact:true}).click();
  await page.getByRole('tab',{name:'Maniobras',exact:true}).click();
  await page.getByRole('tab',{name:'Revisión',exact:true}).click();
  await expect(page.locator('.review-note')).toHaveCount(1);
  await expect(page.locator('.review-note blockquote')).toContainText('Lo revisé, salí lento.');
  expect(errors).toEqual([]);
});

test('@real prepared maneuvers open with measured evidence and replay',async({page})=>{
  const path=new URL('../.local/catalog.json',import.meta.url);
  test.skip(!existsSync(path),'Requires local library');
  const catalog=JSON.parse(readFileSync(path,'utf8'));
  const analysisPath=new URL(`../.local/library/${catalog.generation}/${catalog.defaultRaceId}.maneuvers.json`,import.meta.url);
  test.skip(!existsSync(analysisPath),'Requires prepared maneuvers');
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/');
  await page.getByRole('button',{name:'Analizar regata',exact:true}).click();
  await page.getByRole('tab',{name:'Maniobras',exact:true}).click();
  await expect(page.locator('.maneuver-card').first()).toBeVisible();
  await expect(page.locator('.maneuver-message')).toBeEmpty();
  await page.screenshot({path:'.local/maneuvers-real.png',fullPage:true});
  await page.locator('.maneuver-card').first().getByRole('button',{name:'Ver en replay',exact:true}).click();
  await expect(page.locator('.review-replay-actions')).toContainText('Intervalo');
  await expect(page.locator('#course-map svg')).toBeVisible();
  expect(errors).toEqual([]);
});
