// Escenarios totalmente sintéticos. No son resultados de las 100 regatas reales.
import { validateSession } from './domain.js';

const names = ['Marina López','Tomás Silva','Lucía Costa','Nicolás Ríos','Sofía Vidal','Mateo Torres','Emma Díaz','Bruno Paz','Clara Soler','Pedro Luna','Inés Romero','Felipe Cruz','Alma Ruiz','Santiago Gil'];
function makeRace(index) {
  const duration = 1200 + index * 120;
  const legTime = duration / 4;
  const vertices = [[-35,-350],[25,360],[-45,-300],[25,360],[65,-330]];
  const boats = names.map((name, b) => {
    const points = [];
    for (let t = 0; t <= duration; t += 5) {
      const leg = Math.min(3, Math.floor(t / legTime));
      const u = Math.min(1, (t - leg * legTime) / legTime);
      const [a,z] = [vertices[leg],vertices[leg+1]];
      const sway = (leg % 2 === 0 ? 145 : 62) * Math.sin(Math.PI * u * (leg % 2 === 0 ? 3 : 2));
      const offset = Math.sin(Math.PI*u) * ((b-6)*13 + 20*Math.sin(b*1.7 + index));
      const x = a[0] + (z[0]-a[0])*u + sway + offset;
      const y = a[1] + (z[1]-a[1])*u + Math.sin(Math.PI*u)*((b-6)*6);
      const speed = Math.max(1, 4.6 + 1.15*Math.sin(t/74+b*.5) + .32*Math.cos(t/17+b) + (leg % 2 ? .4 : 0));
      const gain = Math.round((22*Math.sin(t/89+b*.4) + 13*Math.cos(t/47+b)) * (leg % 2 ? .7 : 1));
      points.push({ t, x: +x.toFixed(2), y: +y.toFixed(2), speedKnots: +speed.toFixed(2), courseDeg: 0, leg, gainM: t <= duration-60 && t % legTime < legTime-60 ? gain : null, quality: 'synthetic', turnCandidate: t === 160 + b*5 || t === 760 + b*5 });
    }
    points.forEach((p,i) => { const q = points[Math.min(i+1,points.length-1)]; p.courseDeg = (Math.atan2(q.x-p.x,q.y-p.y)*180/Math.PI+360)%360; });
    return { id: `demo-${index}-boat-${b}`, name, sail: `ARG ${4201+b*17}`, points };
  });
  return { id: `demo-race-${index}`, name: `Regata ${String(4-index).padStart(2,'0')}`, event: ['Entrenamiento de Optimist','Práctica de flota','Clínica de navegación'][index], location:'Cancha de entrenamiento', date:`2026-10-${24-index}`, className:'Optimist', source:{ kind:'demo',label:'Escenario sintético para explorar la interfaz',processingMode:'demonstration' }, wind:{ axisDeg:12 }, marks:[{x:-65,y:-350,label:'Largada',type:'start'},{x:25,y:360,label:'1',type:'mark'},{x:-45,y:-300,label:'2',type:'mark'}], boats };
}
export const demoSession = validateSession({ schemaVersion:1, races:[0,1,2].map(makeRace) });
