export const defaultReview = () => ({schemaVersion:1,revision:0,settings:{markWindowS:5,markNeighbors:3,maneuverNeighbors:6},decisions:{},notes:[]});

/** Local review data, separate from regenerated telemetry and event evidence. */
export function validateReview(input, duration=86400) {
  const fail=()=>{throw new Error('La revisión contiene valores inválidos.');};
  const text=(v,max,required=false)=>{if(typeof v!=='string'||v.length>max||(required&&!v.trim()))fail();return v;};
  const integer=(v,min,max)=>{if(!Number.isInteger(v)||v<min||v>max)fail();return v;};
  const role=v=>{if(!['coach','sailor'].includes(v))fail();return v;};
  const id=v=>{text(v,240,true);if(!/^[a-zA-Z0-9:_-]+$/.test(v)||['__proto__','constructor','prototype'].includes(v))fail();return v;};
  const date=v=>{text(v,40,true);if(!Number.isFinite(Date.parse(v)))fail();return v;};
  if(!input||input.schemaVersion!==1||!input.settings||!input.decisions||typeof input.decisions!=='object'||Array.isArray(input.decisions)||!Array.isArray(input.notes)||input.notes.length>500)fail();
  const settings={markWindowS:integer(input.settings.markWindowS,1,60),markNeighbors:integer(input.settings.markNeighbors,1,100),maneuverNeighbors:integer(input.settings.maneuverNeighbors,1,200)};
  if(Object.keys(input.decisions).length>20000)fail();
  const decisions=Object.fromEntries(Object.entries(input.decisions).map(([key,d])=>{
    id(key);if(!d||!['pending','confirmed','discarded'].includes(d.status))fail();
    return [key,{status:d.status,author:text(d.author,100,true),role:role(d.role),updatedAt:date(d.updatedAt)}];
  }));
  const ids=new Set();
  const notes=input.notes.map(n=>{
    id(n.id);if(ids.has(n.id))fail();ids.add(n.id);
    if(!Number.isFinite(n.start)||!Number.isFinite(n.end)||n.start<0||n.end<n.start||n.end>duration||!['pending','reviewed'].includes(n.status)||!Array.isArray(n.recipients)||n.recipients.length>30||!Array.isArray(n.replies)||n.replies.length>100)fail();
    const replyIds=new Set();
    return {id:n.id,boatId:text(n.boatId,100,true),eventId:n.eventId==null?null:id(n.eventId),start:n.start,end:n.end,text:text(n.text,4000,true),author:text(n.author,100,true),role:role(n.role),recipients:n.recipients.map(v=>text(v,100,true)),status:n.status,createdAt:date(n.createdAt),updatedAt:date(n.updatedAt),replies:n.replies.map(r=>{
      id(r.id);if(replyIds.has(r.id))fail();replyIds.add(r.id);
      return {id:r.id,text:text(r.text,4000,true),author:text(r.author,100,true),role:role(r.role),createdAt:date(r.createdAt)};
    })};
  });
  return {schemaVersion:1,revision:integer(input.revision,0,Number.MAX_SAFE_INTEGER-1),settings,decisions,notes};
}
