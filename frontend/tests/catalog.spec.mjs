import { test, expect } from '@playwright/test';
import { existsSync, readFileSync } from 'node:fs';
const path=new URL('../.local/catalog.json',import.meta.url);
const real=existsSync(path)?JSON.parse(readFileSync(path,'utf8')):null;
const entry=(id,eventId,status='gps_ready')=>({id,eventId,status,event:`Campeonato ${eventId}`,name:`Regata ${id}`,date:'2026-01-01',boatCount:1,preview:[],reason:status==='unavailable'?'Sin telemetría':null});
const fixture={schemaVersion:1,generation:'123',activeRaceCount:3,eventCount:2,defaultRaceId:'a',races:[entry('a','e1'),entry('b','e2'),entry('c','e2','unavailable')]};
const session=id=>({schemaVersion:1,races:[{id,name:`Regata ${id}`,source:{kind:'local'},analysis:{version:'gps-prepared-v1'},boats:[{id:'boat',points:[{t:0,x:0,y:0,leg:0,speedKnots:3},{t:5,x:5,y:5,leg:0,speedKnots:4}]}]}]});

test('all unavailable races retain their reasons, filters and session import',async({page})=>{
  const catalog=structuredClone(fixture),calls=[],errors=[];
  catalog.defaultRaceId=null;
  for(const r of catalog.races){r.status='unavailable';r.reason=`Sin datos para ${r.id}`;}
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(/\/api\/(races\/|session)/.test(r.url()))calls.push(r.url());});
  await page.route('**/api/catalog',r=>r.fulfill({json:catalog}));
  await page.goto('/');
  await expect(page.locator('.race-card')).toHaveCount(3);
  for(const r of catalog.races){
    await expect(page.getByText(r.reason,{exact:true})).toBeVisible();
    await expect(page.locator(`[data-race="${r.id}"]`)).toBeDisabled();
  }
  await expect(page.getByRole('button',{name:'Analizar regata',exact:true})).toBeDisabled();
  await expect(page.getByRole('button',{name:'Comparar barcos',exact:true})).toBeDisabled();
  await expect(page.locator('#sidebar')).toBeHidden();
  await page.getByRole('button',{name:'Mis regatas',exact:true}).click();
  await page.locator('#event-filter').selectOption('e2');
  await page.locator('#status-filter').selectOption('unavailable');
  await page.locator('#race-search').fill('Regata b');
  await expect(page.locator('.race-card')).toHaveCount(1);
  await expect(page.getByText('Sin datos para b',{exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Cómo usar Sail-Data',exact:true}).click();
  await expect(page.locator('#info-dialog')).toBeVisible();
  await page.getByRole('button',{name:'Cerrar ventana',exact:true}).click();
  await page.locator('#main').focus();
  await page.keyboard.press('Space');
  await page.getByRole('button',{name:'Importar sesión',exact:true}).click();
  await page.locator('#file-input').setInputFiles({name:'session.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(session('importada')))});
  await expect(page.locator('h1')).toContainText('Regata importada');
  await expect(page.locator('#sidebar')).toBeVisible();
  await expect(page.getByRole('button',{name:'Comparar barcos',exact:true})).toBeEnabled();
  await expect(page.locator('#course-map svg')).toBeVisible();
  expect(calls).toEqual([]);expect(errors).toEqual([]);
});

test('catalog groups championships, opens one GPS race and recovers from load errors',async({page})=>{
  const calls=[],errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/api/catalog',r=>r.fulfill({json:fixture}));
  let fail=true;
  await page.route('**/api/races/*',r=>{
    const id=new URL(r.request().url()).pathname.split('/').at(-1);calls.push(id);
    return id==='b'&&fail?r.fulfill({status:503,json:{}}):r.fulfill({json:session(id)});
  });
  await page.goto('/');
  await expect(page.locator('.championship-group')).toHaveCount(2);
  await expect(page.locator('.race-card')).toHaveCount(3);
  expect(calls).toEqual(['a']);
  await page.locator('#event-filter').selectOption('e2');
  await expect(page.locator('.race-card')).toHaveCount(2);
  await expect(page.locator('[data-race="c"]')).toBeDisabled();
  await page.locator('[data-race="b"]').click();
  await expect(page.locator('#library-status')).toContainText('Podés volver a intentarlo');
  fail=false;await page.locator('[data-race="b"]').click();
  await expect(page.locator('h1')).toContainText('Regata b');
  await expect(page.locator('#wind-card')).toContainText('Viento pendiente');
  await expect(page.locator('#metrics')).toContainText('Pendientes');
  await expect(page.locator('[data-metric="gain"]')).toBeDisabled();
  await expect(page.locator('#course-map svg')).toBeVisible();
  await page.getByRole('button',{name:'Mis regatas',exact:true}).click();
  await expect(page.locator('#event-filter')).toHaveValue('e2');
  await page.locator('#status-filter').selectOption('gps_ready');
  await expect(page.locator('.race-card')).toHaveCount(1);
  await page.locator('#race-search').fill('no existe');
  await expect(page.locator('.library-empty')).toBeVisible();
  expect(calls).toEqual(['a','b','b']);expect(errors).toEqual([]);
});

test('the debrief selects the active boat and leg and opens moments within that leg',async({page})=>{
  const catalog=structuredClone(fixture);
  Object.assign(catalog.races[0],{status:'analysis_ready',boatCount:2});
  const data=session('a'),race=data.races[0];
  race.analysis={version:'backend-fleet-30s-v1'};
  const point=(t,leg)=>({t,x:t,y:t,leg});
  const gain=(t,leg,gainM)=>({...point(t,leg),gainM,gainStatus:'computed',timestampMs:t*1000,gainStartMs:(t-30)*1000,gainEndMs:t*1000});
  race.boats=[
    {id:'boat',name:'Julio',sail:'ESP 1',points:[
      {...point(0,null),turnCandidate:true,turnAngleDeg:120},
      gain(30,0,40),gain(35,0,-30),gain(60,1,6),gain(65,1,-4),
      {...point(70,1),turnCandidate:true,turnAngleDeg:40},point(75,2),
    ]},
    {id:'other',name:'José',sail:'ESP 295',points:[gain(30,0,50),gain(60,1,9),gain(65,1,-8),point(75,2)]},
  ];
  await page.route('**/api/catalog',r=>r.fulfill({json:catalog}));
  await page.route('**/api/races/*',r=>r.fulfill({json:data}));
  await page.goto('/');
  await page.locator('[data-race="a"]').click();
  const scope=page.locator('#debrief-scope'), moments=page.locator('#moments-list');
  await expect(scope).toHaveText('ESP 1 · Piernas confirmadas');
  await expect(moments.locator('.moment.turn')).toContainText('40°');
  await page.getByRole('button',{name:'Todo el GPS',exact:true}).click();
  await expect(moments.locator('.moment.turn')).toContainText('120°');
  await expect(moments.locator('.moment.gain')).toContainText('+40');

  const p2=page.getByRole('button',{name:'P2',exact:true});
  await p2.click();
  await expect(scope).toHaveText('ESP 1 · Pierna 2');
  await expect(moments.locator('.moment')).toHaveCount(3);
  await expect(moments.locator('.moment.gain')).toContainText('+6');
  await expect(moments.locator('.moment.loss')).toContainText('-4');
  await expect(moments.locator('.moment.turn')).toContainText('40°');
  await expect(moments).not.toContainText('Pierna 1');
  await moments.locator('.moment.loss').click();
  await expect(page.locator('#timeline')).toHaveValue('65');
  await expect(p2).toHaveAttribute('aria-pressed','true');

  await page.locator('.boat-main[data-boat="other"]').click();
  await expect(scope).toHaveText('ESP 295 · Pierna 2');
  await expect(moments.locator('.moment.gain')).toContainText('+9');
  await expect(moments.locator('.moment.loss')).toContainText('-8');
  await page.getByRole('button',{name:'P3',exact:true}).click();
  await expect(scope).toHaveText('ESP 295 · Pierna 3');
  await expect(moments).toContainText('Sin momentos en esta selección');
  await expect(moments.locator('.moment')).toHaveCount(0);
});

test('@real all active races are listed and GPS from another championship loads on demand',async({page})=>{
  test.skip(!real,'Requires the prepared historical library.');
  const requests=[],errors=[];
  page.on('request',r=>{if(r.url().includes('/api/races/'))requests.push(r.url());});
  page.on('pageerror',e=>errors.push(e.message));
  const initial=real.races.find(r=>r.id===real.defaultRaceId);
  const other=real.races.find(r=>r.status!=='unavailable'&&r.eventId!==initial.eventId);
  await page.goto('/');
  await expect(page.locator('.race-card')).toHaveCount(real.activeRaceCount);
  await expect(page.locator('.championship-group')).toHaveCount(real.eventCount);
  expect(requests).toHaveLength(1);
  await page.screenshot({path:'.local/catalog-desktop.png'});
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await expect(page.locator('#sidebar')).not.toBeInViewport();
  expect(await page.locator('#main').evaluate(el=>el.getBoundingClientRect().right<=innerWidth)).toBe(true);
  expect(await page.locator('#event-filter').evaluate(el=>el.getBoundingClientRect().right<=innerWidth)).toBe(true);
  await page.screenshot({path:'.local/catalog-mobile.png',animations:'disabled'});
  await page.locator('#event-filter').selectOption(other.eventId);
  await page.locator(`[data-race="${other.id}"]`).click();
  await expect(page.locator('h1')).toContainText(other.name.trim());
  await expect(page.locator('#course-map svg')).toBeVisible();
  await expect(page.locator('#wind-card')).toContainText(other.status==='analysis_ready'?'Viento estimado':'Viento pendiente');
  if(other.status==='analysis_ready')await expect(page.locator('[data-metric="gain"]')).toBeEnabled();
  else await expect(page.locator('[data-metric="gain"]')).toBeDisabled();
  const before=await page.locator('#time-current').textContent();
  await page.locator('#play-button').click();
  await expect(page.locator('#time-current')).not.toHaveText(before);
  await page.locator('#play-button').click();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.screenshot({path:'.local/gps-mobile.png',fullPage:true,animations:'disabled'});
  await page.setViewportSize({width:1440,height:1000});
  await page.screenshot({path:'.local/gps-desktop.png'});
  await page.getByRole('button',{name:'Mis regatas',exact:true}).click();
  await page.locator('#event-filter').selectOption(initial.eventId);
  await page.locator(`[data-race="${initial.id}"]`).click();
  await expect(page.locator('#wind-card')).toContainText(initial.status==='analysis_ready'?'Viento estimado':'Viento pendiente');
  expect(requests).toHaveLength(3);
  expect(errors).toEqual([]);
});

test('missing geometry remains visible without requesting an already confirmed reference',async({page})=>{
  const catalog=structuredClone(fixture);
  catalog.races[0].reason='Sin geometría y observaciones para la ceñida declarada';
  await page.route('**/api/catalog',r=>r.fulfill({json:catalog}));
  await page.route('**/api/races/*',r=>r.fulfill({json:session('a')}));
  await page.goto('/');
  await page.locator('[data-race="a"]').click();
  await expect(page.locator('.gps-status-note')).toContainText('No hay posiciones utilizables de los controles');
  await expect(page.locator('#wind-card')).not.toContainText('Falta confirmar');
  await expect(page.locator('#metrics')).toContainText('Faltan datos');
});

test('@real Japan 2023 Race3 shows calculated wind and ranks from its own session',async({page})=>{
  const id='695cf820-642f-013c-b57c-342e996a9920';
  test.skip(!real?.races.some(r=>r.id===id&&r.status==='analysis_ready'),'Requires calculated Japan Race3.');
  const raw=JSON.parse(readFileSync(new URL(`../.local/library/${real.generation}/${id}.json`,import.meta.url),'utf8')).races[0];
  const boat=raw.boats.find(b=>b.name.includes('Serizawa'))??raw.boats[0];
  const point=boat.points.find(p=>p.t>=1070&&p.legRank!==null);
  const wind=raw.backendWind.find(w=>w.t===point.t);
  await page.goto('/');await page.locator(`[data-race="${id}"]`).click();
  await page.locator(`[data-boat="${boat.id}"]`).first().click();
  await page.locator('#timeline').fill(String(point.t));
  await expect(page.locator('#wind-card')).toContainText(wind.fromDeg.toLocaleString('es-AR',{minimumFractionDigits:1,maximumFractionDigits:1})+'°');
  await expect(page.locator('#course-map svg')).toHaveAccessibleName(/Viento estimado hacia arriba/);
  await expect(page.locator('#course-map .map-north path')).toHaveAttribute('transform',`rotate(${-wind.fromDeg})`);
  await expect(page.locator('#metrics .metric').first().locator('.metric-value')).toHaveText(`${point.legRank}/ ${point.rankComparedBoats}`);
  await expect(page.locator('.gps-status-note')).toHaveCount(0);
  await page.screenshot({path:'.local/japan-race3-analysis.png',animations:'disabled'});
});
