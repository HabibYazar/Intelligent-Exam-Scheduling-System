import type {Result} from './types';
export const successful=(status:string)=>status==='OPTIMAL'||status==='FEASIBLE';
export function timeLabel(minutes:number):string{
  const t=minutes%1440;
  return String(Math.floor(t/60)).padStart(2,'0')+':'+String(t%60).padStart(2,'0');
}
export function dayLabel(minutes:number):string{return 'Gün '+(Math.floor(minutes/1440)+1);}
export function calendarRows(result:Result,durations:Record<string,number>){
  if(!successful(result.status)&&result.status!=='DRAFT')return [];
  return Object.entries(result.starts).map(([exam,start])=>({
    exam,start,end:start+durations[exam],rooms:result.rooms[exam]||{}
  })).sort((a,b)=>a.start-b.start||a.exam.localeCompare(b.exam));
}
