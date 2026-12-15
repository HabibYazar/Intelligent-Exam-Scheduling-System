import {useState} from 'react';
import type {WorkbookInspection,MappingOptions} from './types';
const fields=[['student_number','Öğrenci numarası',true],['person_id','Ortak kişi kimliği',true],['exam_id','Ders / sınav kodu',true],['instructor_id','Öğretim elemanı kodu',true],['duration_minutes','Sınav süresi (dk)',false],['course_name','Ders adı',false],['program','Bölüm / program',false]] as const;
export function ImportMapping({info,disabled,onImport,onCancel}:{info:WorkbookInspection;disabled:boolean;onImport:(o:MappingOptions)=>void;onCancel:()=>void}){
 const initial=info.sheets.find(s=>fields.filter(f=>f[2]).every(f=>s.suggestions[f[0]]!==undefined))||info.sheets[0];
 const [sheet,setSheet]=useState(initial.name);
 const [mapping,setMapping]=useState<Record<string,number>>(initial.suggestions);
 const [duration,setDuration]=useState(90);
 const [staff,setStaff]=useState('');
 const [confirmed,setConfirmed]=useState(false);
 const current=info.sheets.find(s=>s.name===sheet)!;
 const proctors=staff.split(/[\n,;]+/).map(s=>s.trim()).filter(Boolean);
 const ready=confirmed&&fields.filter(f=>f[2]).every(f=>mapping[f[0]]!==undefined)&&new Set(Object.values(mapping)).size===Object.keys(mapping).length&&proctors.length>0&&new Set(proctors).size===proctors.length&&Number.isInteger(duration)&&duration>0&&duration<=1440;
 return <div className="import-mapping"><div className="section-head"><h2>Sütun eşleştirme</h2><button className="secondary" onClick={onCancel} disabled={disabled}>İptal</button></div>
 <label className="field">Excel sayfası<select value={sheet} disabled={disabled} onChange={e=>{const s=info.sheets.find(x=>x.name===e.target.value)!;setSheet(s.name);setMapping(s.suggestions);setConfirmed(false);}}>{info.sheets.map(s=><option key={s.name}>{s.name}</option>)}</select></label>
 <div className="mapping-grid">{fields.map(([key,label,required])=><label className="field" key={key}>{label}{required?' *':''}<select aria-label={label} disabled={disabled} value={mapping[key]??''} onChange={e=>{const next={...mapping};if(e.target.value==='')delete next[key];else next[key]=Number(e.target.value);setMapping(next);setConfirmed(false);}}><option value="">Eşleştirilmedi</option>{current.headers.map(c=><option key={c.index} value={c.index}>{c.label} (sütun {c.index+1})</option>)}</select></label>)}</div>
 {mapping.duration_minutes===undefined&&<label className="field">Varsayılan sınav süresi (dakika)<input type="number" min="1" max="1440" value={duration||''} disabled={disabled} onChange={e=>setDuration(Number(e.target.value))}/></label>}
 <label className="field">Gözetmen kimlikleri<textarea rows={3} value={staff} disabled={disabled} onChange={e=>setStaff(e.target.value)} placeholder="G001, G002, G003"/><small>Virgül veya satır ile ayırın. Aynı kişi hem hoca hem gözetmense aynı kodu kullanın.</small></label>
 <label className="check-field"><input type="checkbox" checked={confirmed} disabled={disabled} onChange={e=>setConfirmed(e.target.checked)}/> Ortak kişi kimliğinin ÇAP dahil aynı kişiye ait tüm okul numaralarını birleştirdiğini doğruluyorum.</label>
 <p>Salonlar ve tarihler planlama ekranında tanımlanır. Öğretim elemanları ve gözetmenler varsayılan olarak müsait kabul edilir.</p>
 <button className="primary" disabled={disabled||!ready} onClick={()=>onImport({sheet,mapping,default_duration:duration,proctor_ids:proctors,confirm_identity:confirmed})}>Eşleştirmeyi onayla ve aktar</button>
 </div>;
}
