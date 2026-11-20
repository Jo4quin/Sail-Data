import { test, expect } from '@playwright/test';
import { readFile, unlink } from 'node:fs/promises';
import { resolve } from 'node:path';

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
