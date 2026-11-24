import { test, expect } from '@playwright/test';

test('replay labels the focused boat using the observed and estimated 30 s gain',async({page})=>{
  const race={id:'race-a',name:'Regata de prueba',source:{kind:'local'},analysis:{version:'backend-fleet-30s-v1'},boats:[{id:'boat-a',points:[
    {t:0,x:0,y:0,leg:0},
    {t:30,x:3,y:1,leg:0,timestampMs:31000,gainStartMs:1000,gainEndMs:31000,gainM:2,gainStatus:'computed'},
    {t:60,x:6,y:1,leg:0,timestampMs:61000,gainStartMs:31000,gainEndMs:61000,gainM:-2,gainStatus:'computed'},
    {t:90,x:9,y:1,leg:0,timestampMs:91000,gainStartMs:61000,gainEndMs:91000,gainM:1,gainStatus:'computed'},
    {t:120,x:12,y:1,leg:1},
  ]}]};
  await page.route('**/api/catalog',route=>route.fulfill({json:{schemaVersion:1,generation:'123',activeRaceCount:1,eventCount:1,defaultRaceId:race.id,races:[{id:race.id,eventId:'event-a',status:'analysis_ready'}]}}));
  await page.route('**/api/races/*',route=>route.fulfill({headers:{'X-Sail-Predictions':'1'},json:{schemaVersion:1,races:[race]}}));
  await page.route('**/api/predictions/*',route=>route.fulfill({json:{schemaVersion:1,raceId:race.id,modelId:'a'.repeat(64),horizonSeconds:30,boats:{'boat-a':{31000:1,61000:1,91000:1}}}}));
  await page.goto('/');
  await page.getByRole('button',{name:'Abrir análisis'}).click();
  const assessment=page.getByRole('region',{name:'Evaluación del tramo'});
  await expect(assessment).toContainText('Sin estimación');
  const timeline=page.locator('#timeline');
  await timeline.fill('30');
  await expect(assessment).toHaveAttribute('data-outcome','above');
  await expect(assessment).toContainText('Por encima de lo esperado');
  await expect(assessment).toContainText('+1,0 m');
  await expect(assessment).toContainText('Ganancia observada 2,0 m · estimada 1,0 m');
  await timeline.fill('60');
  await expect(assessment).toHaveAttribute('data-outcome','below');
  await expect(assessment).toContainText('Por debajo de lo esperado');
  await expect(assessment).toContainText('-3,0 m');
  await timeline.fill('90');
  await expect(assessment).toHaveAttribute('data-outcome','aligned');
  await expect(assessment).toContainText('En línea con lo esperado');
  await timeline.fill('120');
  await expect(assessment).toContainText('Sin estimación');
  await expect(assessment).not.toHaveAttribute('data-outcome');
});

test('predictor monitoring shows coverage and measured error separately from evaluation',async({page})=>{
  const races=[{id:'a',name:'Regata A',eventId:'e',status:'unavailable'}];
  const predictor={
    schemaVersion:1,current:true,modelId:'a'.repeat(64),updatedAt:'2026-11-22T15:00:00Z',
    decision:'waiting_for_new_races',pendingRaces:1,pendingEvents:1,minRaces:5,minEvents:2,
    races:{a:{labeled:8,predicted:4,maeM:2.5}},
    lastEvaluation:{at:'2026-11-10T15:00:00Z',decision:'retained',candidate:'gps_wind',
      candidateMaeM:3.3,benchmarksMaeM:{active:3.1},races:5}
  };
  await page.route('**/api/catalog',route=>route.fulfill({
    json:{schemaVersion:1,generation:'123',activeRaceCount:1,eventCount:1,races,predictor}
  }));
  await page.goto('/');
  await page.getByText('Estado del modelo',{exact:false}).click();
  await expect(page.getByText('4 de 8 · 50,0 %')).toBeVisible();
  await expect(page.getByRole('row',{name:/Regata A.*4 \/ 8.*2,50 m/})).toBeVisible();
  await expect(page.getByText('Última evaluación en campeonatos reservados')).toBeVisible();
  await expect(page.getByText('3,30 m',{exact:true})).toBeVisible();
});
