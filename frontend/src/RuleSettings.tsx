import React,{useState} from 'react';
import type {Dataset,Configuration,SchedulingRule,RuleKind} from './types';

const kinds:{kind:RuleKind;label:string;hint:string}[]=[
 {kind:'fixed',label:'Sabit sınav',hint:'Dersi belirli gün ve oturuma yerleştir.'},
 {kind:'together',label:'Eş sınavlar',hint:'Seçilen derslerin günü ve oturumu aynı olsun.'},
 {kind:'blocked',label:'Yasaklı gün / periyot',hint:'Seçilen dersleri belirli gün veya oturumlara koyma.'},
 {kind:'heavy_gap',label:'Ağır sınavlar arasında boş gün',hint:'Seçilen dersler arasına takvim günü bırak.'},
 {kind:'daily_count',label:'Günlük sınav sınırı',hint:'Bir öğrenciye aynı gün en fazla kaç sınav düşebilir?'},
 {kind:'adjacent',label:'Art arda sınavlar',hint:'Ortak öğrencisi olan dersler ardışık periyotlara gelmesin.'},
 {kind:'late_days',label:'Geç oturum kullanılan gün sınırı',hint:'Son periyot en fazla kaç günde kullanılsın?'},
 {kind:'used_slots',label:'Kullanılan oturum sayısını azalt',hint:'Mümkün olduğunca az oturum aç.'},
 {kind:'early_slots',label:'Erken oturumları tercih et',hint:'Dersleri günün erken saatlerine yerleştir.'},
];
const name=(kind:RuleKind)=>kinds.find(k=>k.kind===kind)?.label||kind;
const onlySoft=new Set<RuleKind>(['used_slots','early_slots']);
const initial=(id:string,kind:RuleKind):SchedulingRule=>({
 id,kind,enabled:kind==='daily_count',mode:onlySoft.has(kind)?'soft':'soft',
 courses:[],slot:null,days:[],times:[],value:kind==='daily_count'?2:kind==='heavy_gap'?2:3,weight:3
});
export function defaultRules(config:Configuration):SchedulingRule[]{
 const daily=initial('daily-limit','daily_count');daily.enabled=config.daily_limit!==null;daily.value=config.daily_limit??2;daily.mode='soft';
 const adjacent=initial('consecutive','adjacent');adjacent.enabled=Boolean(config.prevent_adjacent);adjacent.mode='soft';
 return [daily,adjacent];
}
const dateFor=(start:string,n:number)=>{
 if(!start||!Number.isInteger(n)||n<0)return '';
 const x=new Date(start+'T00:00:00Z');if(Number.isNaN(x.getTime()))return '';
 x.setUTCDate(x.getUTCDate()+n);return x.toISOString().slice(0,10);
};
const offset=(start:string,value:string)=>{
 if(!start||!value)return null;
 const a=Date.parse(start+'T00:00:00Z'),b=Date.parse(value+'T00:00:00Z');
 const days=(b-a)/86400000;
 return Number.isInteger(days)&&days>=0&&days<90?days:null;
};
const clock=(n:number)=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
export function RuleSettings({rules,onChange,disabled,dataset,startDate,periods}:{
 rules:SchedulingRule[];onChange:(r:SchedulingRule[])=>void;disabled:boolean;
 dataset:Dataset|null;startDate:string;periods:[number,number][];
}){
 const [kind,setKind]=useState<RuleKind>('fixed');
 const [search,setSearch]=useState<Record<string,string>>({});
 const [expanded,setExpanded]=useState<string[]>(['daily-limit','consecutive']);
 const courses=Object.keys(dataset?.durations||{}).sort((a,b)=>a.localeCompare(b,'tr'));
 const change=(id:string,patch:Partial<SchedulingRule>)=>onChange(rules.map(r=>r.id===id?{...r,...patch}:r));
 const days=Array.from({length:90},(_,i)=>({i,date:dateFor(startDate,i)})).filter(x=>x.date).slice(0,90);
 const make=()=>{const r=initial('rule-'+Date.now().toString(36)+Math.floor(Math.random()*1000),kind);
   onChange([...rules,r]);setExpanded(ids=>[...ids,r.id]);};
 const editor=(r:SchedulingRule)=>{
  const selected=new Set(r.courses);
  const filter=(search[r.id]||'').toLocaleLowerCase('tr');
  const visible=courses.filter(c=>selected.has(c)||!filter|| (c+' '+(dataset?.course_names?.[c]||'')).toLocaleLowerCase('tr').includes(filter)).slice(0,40);
  return <div className="rule-detail">
    {r.kind==='fixed'&&<label className="field">Sabitlenecek ders<select aria-label="Sabitlenecek ders" disabled={disabled} value={r.courses[0]||''} onChange={e=>change(r.id,{courses:e.target.value?[e.target.value]:[]})}><option value="">Ders seçin</option>{courses.map(c=><option key={c} value={c}>{c}{dataset?.course_names?.[c]?' — '+dataset.course_names[c]:''}</option>)}</select><small>Hangi dersin tarihini ve oturumunu sabitlemek istiyorsun?</small></label>}
    {(r.kind==='together'||r.kind==='blocked'||r.kind==='heavy_gap')&&
    <div className="rule-course-picker">
      <label className="field">Ders ara<input aria-label={r.id+' ders ara'} value={search[r.id]||''} onChange={e=>setSearch(s=>({...s,[r.id]:e.target.value}))} placeholder="Ders kodu veya adı"/></label>
      <div className="rule-chips">{r.courses.map(c=><span key={c}>{c}<button type="button" title={c+' çıkar'} disabled={disabled} onClick={()=>change(r.id,{courses:r.courses.filter(x=>x!==c)})}>×</button></span>)}</div>
      <div className="rule-course-list">
        {visible.map(c=><label key={c}><input type="checkbox" disabled={disabled||(r.kind==='fixed'&&selected.size>=1&&!selected.has(c))} checked={selected.has(c)} onChange={e=>change(r.id,{courses:e.target.checked?(r.kind==='fixed'?[c]:[...r.courses,c]):r.courses.filter(x=>x!==c)})}/><span><strong>{c}</strong> {dataset?.course_names?.[c]||''}</span></label>)}
      </div>
    </div>}
    {r.kind==='fixed'&&<div className="rule-value-grid"><label className="field">Sabit sınav tarihi<input type="date" disabled={disabled||!startDate} min={startDate} value={r.slot===null?'':dateFor(startDate,Math.floor(r.slot/1440))} onChange={e=>{const n=offset(startDate,e.target.value);change(r.id,{slot:n===null?null:1440*n+(r.slot===null?periods[0][0]:r.slot%1440)});}}/></label><label className="field">Sabit sınav periyodu<select disabled={disabled||!startDate} value={r.slot===null?'':String(r.slot%1440)} onChange={e=>change(r.id,{slot:(r.slot===null?0:Math.floor(r.slot/1440)*1440)+Number(e.target.value)})}><option value="">Periyot seç</option>{periods.map(([s,e])=><option key={s} value={s}>{clock(s)}–{clock(e)}</option>)}</select></label></div>}
    {r.kind==='blocked'&&<><p>Gün ve periyot birlikte seçilirse yalnızca kesişen zamanlar engellenir. Birini boş bırakırsan diğeri tek başına uygulanır.</p><label className="field">Yasaklı günler</label><div className="rule-day-grid">{days.map(x=><label key={x.i}><input type="checkbox" disabled={disabled} checked={r.days.includes(x.i)} onChange={e=>change(r.id,{days:e.target.checked?[...r.days,x.i]:r.days.filter(y=>y!==x.i)})}/>{new Date(x.date+'T00:00:00Z').toLocaleDateString('tr-TR',{timeZone:'UTC',day:'numeric',month:'short'})}</label>)}</div><label className="field">Yasaklı periyotlar</label><div className="rule-day-grid">{periods.map(([s,e])=><label key={s}><input type="checkbox" disabled={disabled} checked={r.times.includes(s)} onChange={e=>change(r.id,{times:e.target.checked?[...r.times,s]:r.times.filter(t=>t!==s)})}/>{clock(s)}–{clock(e)}</label>)}</div></>}
    {(r.kind==='heavy_gap'||r.kind==='daily_count'||r.kind==='late_days')&&<label className="field">{r.kind==='heavy_gap'?'Arada bırakılacak boş takvim günü':r.kind==='daily_count'?'Öğrenci başına günlük maksimum sınav adedi':'Geç oturum için maksimum gün sayısı'}<input type="number" min={r.kind==='heavy_gap'?0:1} max="90" step="1" disabled={disabled} value={r.value} onChange={e=>change(r.id,{value:Number(e.target.value)})}/></label>}
    {r.kind==='late_days'&&<label className="field">Hangi periyot?<select disabled={disabled} value={String(r.times[0]??'')} onChange={e=>change(r.id,{times:e.target.value===''?[]:[Number(e.target.value)]})}><option value="">Son periyot (otomatik)</option>{periods.map(([s,e])=><option key={s} value={s}>{clock(s)}–{clock(e)}</option>)}</select></label>}
    {r.kind==='adjacent'&&<p>Yalnızca ortak öğrencileri bulunan sınavlar için uygulanır.</p>}
    {onlySoft.has(r.kind)&&<p>Bu kural bir optimizasyon hedefidir; takvimi geçersiz saymaz.</p>}
    {r.enabled&&r.mode==='soft'&&<label className="field">Tercih ağırlığı<select disabled={disabled} value={r.weight} onChange={e=>change(r.id,{weight:Number(e.target.value)})}>{[1,2,3,4,5,6,7,8,9,10].map(x=><option key={x} value={x}>{x} / 10</option>)}</select><small>1 düşük, 10 yüksek öncelik. Bu bir olasılık veya yüzde değildir; kural ihlallerine verilen göreli ceza ağırlığıdır. Zorunlu kurallarda kullanılmaz.</small></label>}
  </div>;
 };
 return <section className="rule-panel" aria-label="Kısıt yönetimi">
   <div className="section-head"><div><h3>Kısıt yönetimi</h3><p>Kuralları ayrı ayrı aç, zorunlu ya da esnek olarak belirle. Kod içine ders veya tarih sabitlemiyoruz.</p></div><span className="tag">{rules.filter(r=>r.enabled).length} aktif</span></div>
   <div className="rule-cards">{rules.map(r=><details className="rule-card" key={r.id} open={expanded.includes(r.id)} onToggle={e=>{const isOpen=e.currentTarget.open;setExpanded(ids=>ids.includes(r.id)===isOpen?ids:isOpen?[...ids,r.id]:ids.filter(id=>id!==r.id));}}>
     <summary><span className="rule-head"><input aria-label={r.kind==='adjacent'?'Art arda gelen periyotları engelle':name(r.kind)+' etkin'} type="checkbox" disabled={disabled} checked={r.enabled} onClick={e=>e.stopPropagation()} onChange={e=>change(r.id,{enabled:e.target.checked})}/><span><strong>{name(r.kind)}</strong><small>{kinds.find(k=>k.kind===r.kind)?.hint}</small></span></span><span className="rule-meta">{r.enabled?(r.mode==='hard'?'Zorunlu':'Esnek'):'Kapalı'}</span><span className="rule-expand-indicator" aria-hidden="true">⌄</span></summary>
     <div className="rule-content"><div className="rule-top"><label className="field">Uygulama şekli<select disabled={disabled||!r.enabled||onlySoft.has(r.kind)} aria-label={r.id+' uygulama şekli'} value={r.mode} onChange={e=>change(r.id,{mode:e.target.value as 'hard'|'soft'})}><option value="soft">Tercih — gerekirse ihlal edilebilir</option>{!onlySoft.has(r.kind)&&<option value="hard">Zorunlu — ihlal edilemez</option>}</select></label>
       {!['daily-limit','consecutive'].includes(r.id)&&<button className="secondary" disabled={disabled} onClick={()=>onChange(rules.filter(x=>x.id!==r.id))}>Kuralı sil</button>}</div>
       {editor(r)}
     </div>
   </details>)}</div>
   <div className="rule-add"><label className="field">Yeni kısıt türü<select aria-label="Yeni kısıt türü" value={kind} disabled={disabled} onChange={e=>setKind(e.target.value as RuleKind)}>{kinds.map(x=><option key={x.kind} value={x.kind}>{x.label}</option>)}</select></label><button disabled={disabled||rules.length>=100} onClick={make}>Kısıt ekle +</button></div>
   <p className="subtle">Zorunlu kurallar karşılanmazsa doğrulanmış takvim yayımlanmaz. Esnek kuralların ihlalleri sonuç ekranında listelenir. Salon kapasitesi ve fiziksel kaynak çakışmaları daima korunur.</p>
 </section>;
}
