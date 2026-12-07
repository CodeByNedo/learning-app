function sessionDayRows(session){
 if(!session.segments_json)return [session];
 let segments;try{segments=JSON.parse(session.segments_json);}catch{return [session];}
 const days=new Map();let recorded=0;
 for(const segment of segments){
  let at=Number(segment.start_at)*1000,remaining=Number(segment.seconds);
  if(!Number.isFinite(at)||!Number.isInteger(remaining)||remaining<0)continue;
  recorded+=remaining;
  while(remaining>0){
   const date=new Date(at),next=new Date(date);next.setHours(24,0,0,0);
   const seconds=Math.min(remaining,Math.max(1,Math.ceil((next.getTime()-at)/1000)));
   const key=`${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
   const old=days.get(key);if(old)old.duration_seconds+=seconds;else days.set(key,{...session,started_at:date.toISOString(),duration_seconds:seconds});
   remaining-=seconds;at+=seconds*1000;
  }
 }
 // Pre-upgrade active time has no interval records; retain its original date.
 const remainder=session.duration_seconds-recorded;
 if(remainder>0){const date=new Date(session.started_at),key=`${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;const old=days.get(key);if(old)old.duration_seconds+=remainder;else days.set(key,{...session,duration_seconds:remainder});}
 return [...days.values()];
}
function studyDailyRows(sessions){return sessions.flatMap(sessionDayRows);}
