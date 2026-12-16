import type {CalendarPolicy} from './types';
export const defaultCalendar:CalendarPolicy={end_date:'',weekdays:[0,1,2,3,4],excluded_dates:[],day_start:610,day_end:1080,periods:[[610,720],[730,840],[850,960],[970,1080]]};
const names=['Pzt','Sal','Çar','Per','Cum','Cmt','Paz'];
const time=(n:number)=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
function minute(s:string){const [h,m]=s.split(':').map(Number);return h*60+m;}
export function activeDates(start:string,end:string,weekdays:number[]){
  const a=Date.parse(start+'T00:00:00Z'),b=Date.parse(end+'T00:00:00Z');
  if(!Number.isFinite(a)||!Number.isFinite(b)||b<a||b-a>89*86400000)return [];
  return Array.from({length:Math.floor((b-a)/86400000)+1},(_,i)=>new Date(a+i*86400000))
    .filter(d=>weekdays.includes((d.getUTCDay()+6)%7)).map(d=>d.toISOString().slice(0,10));
}
export function CalendarSettings({start,onStart,policy,onChange,disabled}:{start:string;onStart:(v:string)=>void;policy:CalendarPolicy;onChange:(v:CalendarPolicy)=>void;disabled:boolean}){
  const set=(patch:Partial<CalendarPolicy>)=>onChange({...policy,...patch});
  const dates=activeDates(start,policy.end_date,policy.weekdays);
  const selected=dates.filter(d=>!policy.excluded_dates.includes(d));
  const changePeriod=(i:number,j:0|1,value:string)=>{const n=minute(value);if(!Number.isFinite(n))return;set({periods:policy.periods.map((p,k)=>k===i?(j===0?[n,p[1]]:[p[0],n]):p)});};
  return <div className="calendar-policy">
    <div className="policy-block"><h3>Takvim kapsamı</h3>
    <div className="policy-grid"><label className="field">Takvim başlangıç tarihi<input type="date" disabled={disabled} value={start} onChange={e=>onStart(e.target.value)}/></label><label className="field">Takvim bitiş tarihi<input type="date" min={start||undefined} disabled={disabled} value={policy.end_date} onChange={e=>set({end_date:e.target.value,excluded_dates:[]})}/></label></div>
    <fieldset disabled={disabled}><legend>Sınav yapılacak haftanın günleri</legend><div className="weekday-grid">{names.map((n,i)=><label key={n}><input type="checkbox" checked={policy.weekdays.includes(i)} onChange={e=>set({weekdays:e.target.checked?[...policy.weekdays,i]:policy.weekdays.filter(v=>v!==i)})}/>{n}</label>)}</div></fieldset>
    {dates.length>0&&<fieldset disabled={disabled}><legend>Aktif tarihler ({selected.length})</legend><div className="date-grid">{dates.map(d=><label key={d}><input type="checkbox" checked={!policy.excluded_dates.includes(d)} onChange={e=>set({excluded_dates:e.target.checked?policy.excluded_dates.filter(v=>v!==d):[...policy.excluded_dates,d]})}/>{new Date(d+'T00:00:00Z').toLocaleDateString('tr-TR',{timeZone:'UTC',day:'numeric',month:'short',weekday:'short'})}</label>)}</div></fieldset>}
    </div><div className="policy-block"><h3>Günlük saat aralığı</h3>
    <div className="policy-grid"><label className="field">Günlük başlangıç saati<input type="time" disabled={disabled} value={time(policy.day_start)} onChange={e=>{const n=minute(e.target.value);if(Number.isFinite(n))set({day_start:n});}}/></label><label className="field">Günlük bitiş saati<input type="time" disabled={disabled} value={time(policy.day_end)} onChange={e=>{const n=minute(e.target.value);if(Number.isFinite(n))set({day_end:n});}}/></label></div>
    <h3>Sınav periyotları</h3><p>Başlangıç ve bitiş saatlerini belirleyin.</p>
    {policy.periods.map((p,i)=><div className="period-row" key={i}><strong>{i+1}.</strong><label className="field">Başlangıç<input aria-label={i+1+'. periyot başlangıç'} type="time" disabled={disabled} value={time(p[0])} onChange={e=>changePeriod(i,0,e.target.value)}/></label><label className="field">Bitiş<input aria-label={i+1+'. periyot bitiş'} type="time" disabled={disabled} value={time(p[1])} onChange={e=>changePeriod(i,1,e.target.value)}/></label><button className="secondary" disabled={disabled||policy.periods.length===1} onClick={()=>set({periods:policy.periods.filter((_,k)=>k!==i)})}>Sil</button></div>)}
    <button className="secondary" disabled={disabled||policy.periods.length>=24} onClick={()=>{const end=Math.max(...policy.periods.map(p=>p[1]));set({periods:[...policy.periods,[Math.min(end,1379),Math.min(end+60,1439)]]});}}>Periyot ekle +</button>
    <button className="secondary preset" disabled={disabled} onClick={()=>set({day_start:defaultCalendar.day_start,day_end:defaultCalendar.day_end,periods:defaultCalendar.periods.map(p=>[...p] as [number,number])})}>Okulun 4 periyot şablonu</button>
    </div><p className="policy-summary">{selected.length} aktif gün × {policy.periods.length} periyot = {selected.length*policy.periods.length} aday zaman dilimi. Salon ve personel uygunluğu ayrıca kontrol edilir.</p>
  </div>;
}
