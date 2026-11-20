import { summarySession } from './leg-summary.mjs';
export function maneuverFixture(){
  const session=summarySession(),race=session.races[0];
  race.analysis={version:'gps-prepared-v1'};
  const event={id:'v1:a:1000',boatId:'a',start:6,end:8,leg:0,type:'tack',wind:{fromDeg:0,source:'held_previous',ageS:2},entryKnots:4,minimumKnots:2,exitKnots:4,recoveryS:4,recoveryEndS:10,recoveryLimitS:20,recoveryStatus:'recovered',markSequences:[1],comparisons:[{boatId:'b',startSeparationM:10,gain30M:2,gainRecoveryM:-1}]};
  const data={version:'maneuvers-1',raceId:race.id,durationS:20,boats:race.boats.map(b=>({id:b.id,name:b.name,classId:'c'})),events:[event,{...event,id:'v1:b:2000',boatId:'b',type:'gybe',comparisons:[{boatId:'a',startSeparationM:10,gain30M:-2,gainRecoveryM:1}]}],marks:race.boats.map((b,i)=>({id:`mark:${b.id}:1`,boatId:b.id,sequence:1,leg:0,time:10+i,label:'1',speeds:[[-10,-5,2],[-5,0,4+i],[0,10,5+i]]}))};
  const catalog={schemaVersion:1,generation:'123',activeRaceCount:1,eventCount:1,defaultRaceId:race.id,races:[{id:race.id,eventId:'e',status:'gps_ready',event:'Campeonato',name:race.name,date:'2026-01-01',boatCount:2,duration:20,preview:[]}]};
  return {session,data,catalog};
}
