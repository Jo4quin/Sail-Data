import { test, expect } from '@playwright/test';
import { existsSync, readFileSync } from 'node:fs';
const path=new URL('../.local/session.json',import.meta.url);
const real=existsSync(path)?JSON.parse(readFileSync(path,'utf8')):null;
const catalogPath=new URL('../.local/catalog.json',import.meta.url);
const catalog=existsSync(catalogPath)?JSON.parse(readFileSync(catalogPath,'utf8')):null;

test('@real connected real replay, comparison, library and mobile layout',async({page})=>{
  test.skip(!real || real.races[0].analysis?.version==='backend-fleet-30s-v1','This test exercises the legacy descriptive session.');
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/');
  await expect(page.locator('#source-pill')).toHaveText('Datos reales');
  await expect(page.locator('h1')).toContainText(real.races[0].name);
  await expect(page.locator('#fleet-count')).toHaveText(String(real.races[0].boats.length));
  await expect(page.locator('[data-leg="confirmed"]')).toHaveAttribute('aria-pressed','true');
  await expect(page.locator('#wind-card')).toContainText('Experimental');
  await expect(page.locator('#wind-card')).toContainText('Sentido e intensidad del viento sin validar');
  await expect(page.locator('#metrics .metric').nth(1)).toContainText('Frente a la mediana');
  expect(await page.locator('.map-control').count()).toBeGreaterThanOrEqual(5);
  await expect(page.locator('.map-control').filter({hasText:'LARGADA'})).toHaveCount(1);
  await expect(page.locator('.map-control').filter({hasText:'LLEGADA'})).toHaveCount(1);
  expect(await page.locator('.moment').count()).toBeGreaterThanOrEqual(2);
  await page.locator('[data-metric="gain"]').click();
  await expect(page.locator('#speed-chart svg')).toBeVisible();
  await page.locator('[data-metric="speed"]').click();
  const confirmedEnd=Number(await page.locator('#timeline').getAttribute('max'));
  await page.locator('[data-leg="all"]').click();
  expect(Number(await page.locator('#timeline').getAttribute('max'))).toBeGreaterThan(confirmedEnd);
  await page.locator('[data-leg="confirmed"]').click();
  // The beginning has insufficient history; a missing gain is not replaced by zero.
  await expect(page.locator('#wind-card')).toContainText('Sin señal');
  await expect(page.locator('#metrics .metric').nth(1)).toContainText('—');
  const before=await page.locator('#time-current').textContent();
  await page.locator('#play-button').click();
  await expect(page.locator('#time-current')).not.toHaveText(before);
  await page.locator('#play-button').click();
  const moment=page.locator('.moment').first();
  const momentTime=Number(await moment.getAttribute('data-time'));
  await moment.click();
  expect(Number(await page.locator('#timeline').inputValue())).toBe(momentTime);
  await page.getByRole('tab',{name:'Comparación',exact:true}).click();
  await expect(page.locator('.comparison-boat')).toHaveCount(3);
  await page.getByRole('tab',{name:'Calidad de datos'}).click();
  await expect(page.locator('.quality-card')).toContainText('TracTrac');
  await page.getByRole('button',{name:'Mis regatas',exact:true}).click();
  await expect(page.locator('.race-card')).toHaveCount(real.races.length);
  await page.locator('[data-race]').last().click();
  await expect(page.locator('h1')).toContainText(real.races.at(-1).name);
  await page.screenshot({path:'.local/preview-real.png',fullPage:true});
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.getByRole('button',{name:'Mostrar selección de barcos'}).click();
  await page.locator('.boat-main').nth(3).click();
  await expect(page.locator('.boat-main').nth(3)).toHaveAttribute('aria-pressed','true');
  expect(errors).toEqual([]);
});

test('explicit synthetic demo supports replay, comparison and race selection',async({page})=>{
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  // CI can exercise the product without a local dataset or a fake real-data API.
  await page.route('**/api/session',route=>route.abort());
  await page.goto('/?demo=1');
  await expect(page.locator('#source-pill')).toHaveText('Demo interactiva');
  await expect(page.locator('#course-map svg')).toBeVisible();
  const before=await page.locator('#time-current').textContent();
  await page.locator('#play-button').click();
  await expect(page.locator('#time-current')).not.toHaveText(before);
  await page.locator('#play-button').click();
  await page.getByRole('tab',{name:'Comparación',exact:true}).click();
  await expect(page.locator('.comparison-boat')).toHaveCount(3);
  await page.getByRole('button',{name:'Mis regatas',exact:true}).click();
  const cards=page.locator('[data-race]');
  expect(await cards.count()).toBeGreaterThan(1);
  await cards.last().click();
  await expect(page.locator('#source-pill')).toHaveText('Demo interactiva');
  await expect(page.locator('#course-map svg')).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  expect(errors).toEqual([]);
});

test('local source directories are not served and the API is read-only',async({request})=>{
  for(const path of ['/.local/session.json','/scripts/connect_data.py','/docs/INTEGRACION_DATOS.md']) {
    expect((await request.get(path)).status()).toBe(403);
  }
  expect((await request.post('/api/session',{data:{}})).status()).toBe(405);
});

test('missing session shows recovery and explicit demo only',async({page})=>{
  await page.route('**/api/catalog',route=>route.fulfill({status:404,body:'{}'}));
  await page.route('**/api/session',route=>route.fulfill({status:404,body:'{}'}));
  await page.goto('/');
  await expect(page.getByRole('alert')).toContainText('npm run connect');
  await expect(page.locator('#course-map')).toHaveCount(0);
  await page.getByRole('button',{name:'Cargar archivo JSON'}).click();
  await expect(page.locator('#info-dialog')).toBeVisible();
  await page.getByRole('button',{name:'Cerrar ventana'}).click();
  await page.getByRole('button',{name:'Explorar demo sintética'}).click();
  await expect(page.locator('#source-pill')).toHaveText('Demo interactiva');
});

test('@real backend replay exposes current ranks and trailing fixed-cohort gains',async({page})=>{
  test.skip(real?.races[0]?.analysis?.version!=='backend-fleet-30s-v1','Requires the current Melilla connection.');
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  const r=real.races[0],b=r.boats[0];
  await page.goto('/');
  if(catalog)await page.locator(`[data-race="${r.id}"]`).click();
  await expect(page.locator('#source-pill')).toHaveText('Datos reales');
  await expect(page.locator('#wind-card')).toContainText('Viento estimado');
  await expect(page.locator('#wind-card')).toContainText('Promedio acumulado');
  const point=b.points.find(p=>p.t===210);
  const metrics=page.locator('#metrics .metric');
  await expect(metrics.nth(0)).toContainText('Puesto en la pierna');
  await expect(metrics.nth(0).locator('.metric-value')).toHaveText(`${point.legRank}/ ${point.rankComparedBoats}`);
  await expect(metrics.nth(1)).toContainText('Ganancia · últimos 30 s');
  await expect(metrics.nth(1)).toContainText(`${point.gainPeers} rivales`);
  const signed=n=>`${n>0?'+':''}${n.toLocaleString('es-AR',{maximumFractionDigits:0})}`;
  await expect(metrics.nth(2).locator('.metric-value')).toHaveText(signed(point.positionsGained));
  await page.locator('[data-action="source"]').first().click();
  await expect(page.locator('#info-dialog')).toContainText('no son el puesto general de regata');
  await expect(page.locator('#info-dialog')).toContainText('Posiciones sincronizadas a 1 s');
  await page.getByRole('button',{name:'Cerrar ventana'}).click();
  await page.locator('[data-metric="gain"]').click();
  await expect(page.locator('#speed-chart svg')).toHaveAttribute('aria-label',/30 segundos/);
  await expect(page.locator('.map-legend')).toContainText('últimos 30 s');
  await page.getByRole('tab',{name:'Comparación',exact:true}).click();
  await expect(page.locator('.comparison-boat')).toHaveCount(3);
  await expect(page.locator('.comparison-boat').first()).toContainText('Puestos en el grupo · 30 s');
  await page.getByRole('tab',{name:'Calidad de datos'}).click();
  await expect(page.locator('.quality-card')).toContainText('Rivales fijos · últimos 30 s');
  await page.getByRole('tab',{name:'Recorrido',exact:true}).click();
  await page.getByRole('button',{name:'Volver al inicio'}).click();
  await expect(page.locator('#metrics .metric').nth(1)).toContainText('—');
  await expect(page.locator('#metrics .metric').nth(2)).toContainText('—');
  await page.screenshot({path:'.local/backend-desktop.png',fullPage:true});
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await expect(page.locator('#sidebar')).not.toBeInViewport();
  await page.screenshot({path:'.local/backend-mobile.png',fullPage:true});
  await page.getByRole('button',{name:'Mostrar selección de barcos'}).click();
  await page.locator('.boat-main').nth(3).click();
  await expect(page.locator('.boat-main').nth(3)).toHaveAttribute('aria-pressed','true');
  expect(errors).toEqual([]);
});
