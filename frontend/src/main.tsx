import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {api,setToken,storedToken,onSessionExpired,ApiError} from './api';
import {calendarRows,dayLabel,timeLabel,successful} from './calendar';
import type {Dataset,Conflicts,Run,Result,Configuration,Session,PersonalSchedule,Diagnostics,AuditEvent} from './types';
import './style.css';
import {CalendarSettings,defaultCalendar} from './CalendarSettings';
import {RoomSettings,sourceRooms} from './RoomSettings';
import {ImportMapping} from './ImportMapping';
import {ScheduleBoard,loadColors} from './ScheduleBoard';
import type {ScheduleMode} from './ScheduleBoard';
import type {WorkbookInspection,RoomPolicy} from './types';
const sections=[['overview','Genel bakış','overview'],['data','Veri yönetimi','data'],['rooms','Salonlar','rooms'],['settings','Planlama ayarları','settings'],['schedule','Sınav takvimi','schedule'],['conflicts','Çakışma analizi','conflicts'],['history','Çözüm geçmişi','history'],['audit','İşlem kayıtları','audit']] as const;
type View=typeof sections[number][0];
function SymbolIcon({name}:{name:View|'users'|'book'|'layers'|'check'|'arrow'}){
 const shapes:Record<string,string>={overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',data:'M4 6c0-2 16-2 16 0v12c0 2-16 2-16 0z M4 6c0 2 16 2 16 0 M4 12c0 2 16 2 16 0',rooms:'M3 21h18 M5 21V4h14v17 M9 8h2m2 0h2 M9 12h2m2 0h2 M10 21v-5h4v5',settings:'M4 6h16M4 12h16M4 18h16 M8 3v6m8 0v6m-5 0v6',schedule:'M4 5h16v16H4z M4 10h16M8 3v4m8-4v4 M8 14h2m4 0h2m-8 4h2m4 0h2',conflicts:'M12 3v6m0 6v6M3 12h6m6 0h6 M9 9l6 6m0-6-6 6',history:'M3 12a9 9 0 1 0 3-7 M3 4v6h6 M12 7v5l4 2',audit:'M7 3h10v3h3v15H4V6h3z M7 6h10 M8 11h8m-8 5h8',users:'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M17 4a4 4 0 0 1 0 7m4 10v-2a4 4 0 0 0-3-4',book:'M12 5c-3-2-6-2-9-1v15c3-1 6-1 9 1 3-2 6-2 9-1V4c-3-1-6-1-9 1z M12 5v15',layers:'M12 3l9 5-9 5-9-5z M3 12l9 5 9-5 M3 16l9 5 9-5',check:'M4 12l5 5L20 6',arrow:'M4 12h16m-6-6 6 6-6 6'};
 return <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={shapes[name]}/></svg>;
}

const defaultConfig:Configuration={daily_limit:2,daily_minutes_limit:null,min_gap:0,prevent_adjacent:false,minimum_conflict_fallback:true,calendar:defaultCalendar,proctors_per_room:1,time_limit:30};
const setupKey=(id:string)=>'iess:planning:v1:'+id;
const selectedKey='iess:selected-dataset:v1';
function readStorage(key:string){try{return localStorage.getItem(key);}catch{return null;}}
function writeStorage(key:string,value:string){try{localStorage.setItem(key,value);}catch{/* Browser storage may be unavailable. */}}
function readSetup(id:string):Configuration|null{
  try{const raw=readStorage(setupKey(id));if(!raw)return null;const value=JSON.parse(raw);if(!value||typeof value!=='object'||Array.isArray(value))return null;
    if(value.room_policy&&(!Array.isArray(value.room_policy.rooms)||value.room_policy.rooms.some((r:unknown)=>!r||typeof r!=='object'||!('room_id' in r)||!('capacity' in r))))return null;
    return {...defaultConfig,...value};
  }catch{return null;}
}
function datasetLabel(d:Dataset){return d.dataset_id.slice(0,8)+' · '+d.exams+' sınav · '+d.people.toLocaleString('tr-TR')+' öğrenci'+(d.created_at?' · '+new Date(d.created_at).toLocaleString('tr-TR'):'');}
const statusLabel=(s:string)=>(({OPTIMAL:'Optimal',FEASIBLE:'Geçerli',DRAFT:'Çakışmalı taslak',INFEASIBLE:'Çözümsüz',UNKNOWN:'Sonuç belirsiz',VALIDATION_FAILED:'Doğrulama başarısız',MODEL_INVALID:'Model geçersiz'} as Record<string,string>)[s]||s);
function Admin({logout}:{logout:()=>void}){
  const [view,setView]=useState<View>('overview');
  const [datasets,setDatasets]=useState<Dataset[]>([]);
  const [active,setActive]=useState<Dataset|null>(null);
  const [conflicts,setConflicts]=useState<Conflicts|null>(null);
  const [runs,setRuns]=useState<Run[]>([]);
  const [result,setResult]=useState<Result|null>(null);
  const [editorWindows,setEditorWindows]=useState<[number,number][]>([]);
  const [editorRooms,setEditorRooms]=useState<{room_id:string;capacity:number}[]>([]);
  const [baseRun,setBaseRun]=useState<string|null>(null);
  const [undo,setUndo]=useState<Result[]>([]);
  const [dirty,setDirty]=useState(false);
  const [config,setConfig]=useState<Configuration>(defaultConfig);
  const [configOwner,setConfigOwner]=useState<string|null>(null);
  const [copySource,setCopySource]=useState('');
  const [setupNotice,setSetupNotice]=useState('');
  useEffect(()=>{if(active&&configOwner===active.dataset_id)writeStorage(setupKey(configOwner),JSON.stringify(config));},[active,configOwner,config]);
  const [busy,setBusy]=useState('');
  const [error,setError]=useState('');
  const [tab,setTab]=useState<'calendar'|'rooms'>('calendar');
  const [scheduleMode,setScheduleMode]=useState<ScheduleMode>('week');
  const [file,setFile]=useState<File|null>(null);
  const [inspection,setInspection]=useState<WorkbookInspection|null>(null);
  const [day,setDay]=useState('all');
  const [resultDate,setResultDate]=useState<string|null>(null);
  const [message,setMessage]=useState('');
  const [audit,setAudit]=useState<AuditEvent[]>([]);
  const [diagnostics,setDiagnostics]=useState<Diagnostics|null>(null);
  function dateLabel(d:number){if(!resultDate)return 'Gün '+(d+1);const dt=new Date(resultDate+'T00:00:00Z');dt.setUTCDate(dt.getUTCDate()+d);return dt.toLocaleDateString('tr-TR',{timeZone:'UTC'});}
  async function task(label:string,fn:()=>Promise<void>){
    setBusy(label);setError('');
    try{await fn();}catch(e){setError(e instanceof Error?e.message:String(e));}
    finally{setBusy('');}
  }
  async function openEditor(r:Result){setResult(r);setBaseRun(r.run_id||null);setUndo([]);setDirty(false);setEditorWindows([]);setEditorRooms([]);if(r.run_id&&['OPTIMAL','FEASIBLE','DRAFT'].includes(r.status)){const data=await api.editor(r.run_id);setEditorWindows(data.windows);setEditorRooms(data.room_order.map(room_id=>({room_id,capacity:data.capacities[room_id]})));}}
  async function moveExam(exam:string,start:number){if(!result||!baseRun||result.starts[exam]===start)return;const old=result;const next=await api.draft(baseRun,{...old.starts,[exam]:start});setUndo(u=>[...u,old]);setResult({...next,run_id:baseRun});setDirty(true);setMessage('');}
  async function saveDraft(){if(!result||!baseRun||!active)return;const saved=await api.draft(baseRun,result.starts,true);await openEditor(saved);setRuns(await api.runs(active.dataset_id));setMessage('Taslak kaydedildi.');}
  async function select(d:Dataset){
    const local=readSetup(d.dataset_id);
    setConfigOwner(null);setCopySource('');setSetupNotice('');setActive(d);setEditorWindows([]);setEditorRooms([]);setBaseRun(null);setDirty(false);setUndo([]);setConfig({...defaultConfig});setDiagnostics(null);setResult(null);setResultDate(null);setMessage('');setConflicts(null);setRuns([]);setDay('all');
    const [c,h]=await Promise.all([api.conflicts(d.dataset_id),api.runs(d.dataset_id)]);
    setConflicts(c);setRuns(h);
    let saved:Configuration|null=null;
    if(h.length){
      const detail=await api.run(h[0].run_id);
      saved={...defaultConfig,...detail.configuration};
      setResultDate(detail.configuration.start_date||null);
      await openEditor({...detail.result,run_id:detail.run_id});
    }
    setConfig(local||saved||{...defaultConfig});
    setConfigOwner(d.dataset_id);
    writeStorage(selectedKey,d.dataset_id);
    if(local||saved)setSetupNotice(local?'Bu veri setinin tarayıcıdaki planlama ayarları geri yüklendi.':'Son kayıtlı çözümün ayarları geri yüklendi.');
  }
  async function copyRoomsFrom(id:string){
    const source=datasets.find(d=>d.dataset_id===id);
    if(!source||!active||source.dataset_id===active.dataset_id)return;
    let policy:RoomPolicy|null=null;
    const local=readSetup(id)?.room_policy;
    if(local?.rooms.length)policy=local;
    if(!policy){
      const history=await api.runs(id);
      if(history.length){const saved=(await api.run(history[0].run_id)).configuration.room_policy;if(saved?.rooms.length)policy=saved;}
    }
    if(!policy)policy=sourceRooms(source.capacities);
    if(!policy.rooms.length)throw new Error('Seçilen veri setinde kullanılabilir salon listesi yok.');
    if(policy.rooms.some(r=>typeof r.room_id!=='string'||!r.room_id.trim()||!Number.isInteger(r.capacity)||r.capacity<=0)||new Set(policy.rooms.map(r=>r.room_id)).size!==policy.rooms.length)throw new Error('Kaynak salon listesinde eksik veya tekrarlı kayıt var.');
    // Copy names, capacity and priority only. The target dataset keeps its own availability policy.
    setConfig(c=>({...c,room_policy:{rooms:policy!.rooms.map(r=>({...r})),respect_availability:true}}));
    setSetupNotice(policy.rooms.length+' salon aktarıldı. Hedef veri setindeki salon uygunluklarını kontrol edin.');
  }
  async function refresh(){const list=await api.datasets();setDatasets(list);return list;}
  useEffect(()=>{void task('Veriler yükleniyor',async()=>{const list=await refresh();if(list.length)await select(list.find(d=>d.dataset_id===readStorage(selectedKey))||list[0]);});},[]);
  const disabled=!!busy;
  const rows=active&&result?calendarRows(result,active.durations):[];
  const days=[...new Set(rows.map(r=>Math.floor(r.start/1440)))];
  const shown=rows.filter(r=>day==='all'||String(Math.floor(r.start/1440))===day);
  const roomList=(config.room_policy||sourceRooms(active?.capacities)).rooms;
  const seatsTotal=roomList.reduce((sum,r)=>sum+Math.max(0,r.capacity||0),0);
  const proctors=config.proctor_policy?.ids||active?.proctor_ids||[];
  const proctorValid=proctors.length>0&&proctors.every(p=>p.trim()&&p===p.trim())&&new Set(proctors).size===proctors.length;
  const updateProctors=(ids:string[])=>setConfig(c=>({...c,proctor_policy:{ids,respect_availability:c.proctor_policy?.respect_availability??true}}));
  const times=[...new Set(shown.map(r=>r.start%1440))].sort((a,b)=>a-b);
  const shownDays=days.filter(d=>day==='all'||String(d)===day);
  const go=(v:View)=>{setView(v);window.scrollTo({top:0,behavior:'auto'});};
  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><span className="mark"><SymbolIcon name="schedule"/></span><div><strong>IESS</strong><small>Sınav planlama</small></div></div>
      <div className="nav-label">Çalışma alanı</div>
      <nav aria-label="Çalışma alanı">{sections.map(([id,label])=><button key={id} className={view===id?'nav-item active':'nav-item'} aria-label={label} title={label} aria-current={view===id?'page':undefined} onClick={()=>go(id)}><SymbolIcon name={id}/><span>{label}</span></button>)}</nav>
      <div className="side-note"><span className="dot"/> Yerel demo <small>Sentetik veri ortamı</small></div>
    </aside>
    <main className="workspace">
      <header className="topbar" id="overview"><div><div className="eyebrow">Akademik planlama</div><h1>{view==='overview'?'Sınav planlama':sections.find(s=>s[0]===view)?.[1]}</h1></div><div className="controls"><span className="tag"><span className="dot"/> CP-SAT</span><button className="secondary" disabled={disabled} onClick={logout}>Çıkış</button></div></header>
      {busy&&<div className="notice" role="status">{busy}</div>}
      {error&&<div className="error" role="alert">{error}<button onClick={()=>setError('')}>Kapat</button></div>}
      <div hidden={view!=='overview'}>
      <section className="hero"><div><span className="hero-kicker"><SymbolIcon name="check"/> Öğrenci merkezli optimizasyon</span><h2>Bir takvim. Sıfır çakışma.</h2><p>Veriyi aktar, kaynakları düzenle ve sınav takvimini oluştur.</p></div><button disabled={disabled} onClick={()=>go(active?'settings':'data')}>{active?'Planlamaya başla':'Veri yükle'} <SymbolIcon name="arrow"/></button></section>
      <section className="metrics" aria-label="Veri istatistikleri">
        {([['Benzersiz öğrenci',active?.people,'users'],['Sınav',active?.exams,'book'],['Çoklu kayıtlı kişi',active?.multi_registration_people,'layers'],['Salon',active?roomList.length:undefined,'rooms'],['Olası çakışma çifti',conflicts?.conflict_pair_count,'conflicts']] as const).map(([label,value,icon])=><article key={label}><div className="metric-icon"><SymbolIcon name={icon}/></div><small>{label}</small><strong>{typeof value==='number'?value.toLocaleString('tr-TR'):'—'}</strong></article>)}
      </section>
      <div className="dashboard-grid"><section className="panel flow-panel"><div className="section-head"><h2>Planlama akışı</h2><span className="tag">4 adım</span></div>
        {([['data','Veri yönetimi',active?active.registrations.toLocaleString('tr-TR')+' okul numarası':'Veri seti seçin'],['rooms','Salonlar',active?roomList.length+' salon · '+seatsTotal.toLocaleString('tr-TR')+' koltuk':'Kaynakları tanımlayın'],['settings','Planlama ayarları',config.start_date&&config.calendar?.end_date?config.start_date+' – '+config.calendar.end_date:'Tarih ve periyotları belirleyin'],['schedule','Sınav takvimi',result?statusLabel(result.status):'Henüz çözüm yok']] as const).map(([id,label,detail],i)=><button key={id} className="flow-step" onClick={()=>go(id)}><span className="step-number">{i+1}</span><span className="flow-copy"><strong>{label}</strong><small>{detail}</small></span><SymbolIcon name="arrow"/></button>)}
      </section><section className="panel conflict-preview"><div className="section-head"><h2>Çakışma yoğunluğu</h2><button className="secondary" onClick={()=>go('conflicts')}>Tümü</button></div><p>En çok ortak öğrencisi olan ders çiftleri</p>
        {conflicts?.top_pairs.slice(0,5).map(p=><div className="conflict-bar" key={JSON.stringify([p.exam_a,p.exam_b])}><div><strong>{p.exam_a} / {p.exam_b}</strong><span>{p.shared_people}</span></div><progress aria-label={p.exam_a+' '+p.exam_b} max={Math.max(1,conflicts.top_pairs[0]?.shared_people||1)} value={p.shared_people}/></div>)}
        {!conflicts?.top_pairs.length&&<p className="empty">Veri aktarıldığında analiz burada görünür.</p>}</section></div>
      </div>
      <section className="panel" id="data" hidden={view!=='data'}><div className="section-head"><div><div className="eyebrow">01 / DATASET</div><h2>Veri yönetimi</h2></div><button className="secondary" disabled={disabled} onClick={()=>void task("Şablon indiriliyor",()=>api.download("/datasets/template","iess-template.xlsx"))}>Excel şablonu indir ↓</button></div>
        <p>Okulun Excel dosyasını yükleyin veya standart şablonu kullanın. Kimlik sütunları metin olmalıdır.</p>
        <div className="controls"><input aria-label="Excel dosyası" type="file" accept=".xlsx" disabled={disabled} onChange={e=>{setFile(e.target.files?.[0]??null);setInspection(null);}}/><button disabled={disabled||!file} onClick={()=>void task('Excel doğrulanıyor',async()=>{if(!file)return;const info=await api.inspect(file);if(!info.legacy){setInspection(info);return;}const d=await api.upload(file);await refresh();await select(d);setFile(null);setInspection(null);})}>Veriyi aktar</button><button className="secondary" disabled={disabled} onClick={()=>void task('Demo oluşturuluyor',async()=>{const d=await api.demo();await refresh();await select(d);})}>Sentetik demo oluştur</button></div>
        {inspection&&!inspection.legacy&&file&&<ImportMapping key={file.name+file.lastModified} info={inspection} disabled={disabled} onCancel={()=>setInspection(null)} onImport={options=>void task('Excel eşleştirmesi doğrulanıyor',async()=>{const d=await api.mappedImport(file,options);await refresh();await select(d);setFile(null);setInspection(null);go('rooms');})}/>}
        <label className="field">Kayıtlı veri seti<select disabled={disabled} value={active?.dataset_id||''} onChange={e=>{const d=datasets.find(v=>v.dataset_id===e.target.value);if(d)void task('Veri seti açılıyor',()=>select(d));}}><option value="" disabled>Veri seti seçin</option>{datasets.map(d=><option key={d.dataset_id} value={d.dataset_id}>{datasetLabel(d)}</option>)}</select></label>
        {active?.mapped_import&&<p className="subtle">Eşleştirilen veri · {active.programs?.length||0} program · Salonları ve takvimi tanımlayın.</p>}
        {active&&<button className="secondary" disabled={disabled} onClick={()=>{if(window.confirm('Bu veri seti ve tüm çözüm geçmişi kalıcı olarak silinsin mi? Aktif yayımlanmış takvim silinemez.'))void task('Veri seti siliniyor',async()=>{await api.deleteDataset(active.dataset_id);setConfigOwner(null);setActive(null);setResult(null);setResultDate(null);setConflicts(null);setRuns([]);setDiagnostics(null);setMessage('');const list=await refresh();if(list.length)await select(list[0]);});}}>Aktif olmayan veri setini sil</button>}
      </section>
      <section className="panel" id="rooms" hidden={view!=='rooms'}><div className="eyebrow">RESOURCE / ROOMS</div><h2>Salon yönetimi</h2><RoomSettings original={sourceRooms(active?.capacities)} policy={config.room_policy||sourceRooms(active?.capacities)} onChange={room_policy=>setConfig(c=>({...c,room_policy}))} disabled={disabled||!active}/></section>
      <div className="workpanels">
        <section className="panel" id="conflicts" hidden={view!=='conflicts'}><div className="eyebrow">02 / CONFLICT GRAPH</div><h2>Çakışma analizi</h2><p>Ortak öğrencisi olan sınav çiftleri. Bunlar planlanmış çakışmalar değil, önlenmesi gereken olası çakışmalardır.</p><div className="table-wrap"><table><thead><tr><th>Sınav A</th><th>Sınav B</th><th>Ortak kişi</th></tr></thead><tbody>{conflicts?.top_pairs.map(p=><tr key={JSON.stringify([p.exam_a,p.exam_b])}><td>{p.exam_a}</td><td>{p.exam_b}</td><td><span className="count">{p.shared_people}</span></td></tr>)}</tbody></table>{!conflicts?.top_pairs.length&&<p className="empty">Gösterilecek sınav çifti yok.</p>}</div></section>
        <section className="panel" id="settings" hidden={view!=='settings'}><div className="eyebrow">03 / SOLVER</div><h2>Optimizasyon ayarları</h2><div className="planning-context"><label className="field planning-dataset">Planlama veri seti<select aria-label="Planlama veri seti" disabled={disabled} value={active?.dataset_id||''} onChange={e=>{const d=datasets.find(v=>v.dataset_id===e.target.value);if(d)void task('Veri seti açılıyor',()=>select(d));}}><option value="" disabled>Veri seti seçin</option>{datasets.map(d=><option key={d.dataset_id} value={d.dataset_id}>{datasetLabel(d)}</option>)}</select></label><div><strong>Salonlar</strong><span>{roomList.length} salon · {seatsTotal.toLocaleString('tr-TR')} koltuk</span></div><div><strong>Gözetmenler</strong><span>{proctors.length} kişi</span></div>{active&&<button className="secondary" disabled={disabled} onClick={()=>go('rooms')}>Salonları düzenle</button>}{!active&&<button className="secondary" disabled={disabled} onClick={()=>go('data')}>Veri seti seç</button>}</div>{!active||roomList.length===0?<div className="planning-warning" role="status">{!active?'Takvim oluşturmak için önce veri seti seçin.':'Bu veri setinde salon yok. Salonları düzenleyin veya önceki bir veri setinden salon listesini aktarın.'}</div>:null}{active&&datasets.some(d=>d.dataset_id!==active.dataset_id)&&<div className="room-copy"><label className="field">Başka veri setinden salon listesi<select aria-label="Salon listesi kaynağı" disabled={disabled} value={copySource} onChange={e=>setCopySource(e.target.value)}><option value="">Kaynak veri seti seçin</option>{datasets.filter(d=>d.dataset_id!==active.dataset_id).map(d=><option key={d.dataset_id} value={d.dataset_id}>{datasetLabel(d)}</option>)}</select></label><button className="secondary" disabled={disabled||!copySource} onClick={()=>{if(roomList.length&&!window.confirm('Mevcut salon listeniz seçilen listeyle değiştirilsin mi?'))return;void task('Salon listesi aktarılıyor',()=>copyRoomsFrom(copySource));}}>Salon listesini aktar</button></div>}{setupNotice&&<p className="subtle" role="status">{setupNotice}</p>}<div className="lock">✓ Zorunlu: sıfır öğrenci, salon ve personel çakışması</div><CalendarSettings start={config.start_date||''} onStart={v=>setConfig({...config,start_date:v||null})} policy={config.calendar||defaultCalendar} onChange={calendar=>setConfig({...config,calendar})} disabled={disabled}/>
          <div className="solver-bottom"><h3>Gözetmen yönetimi</h3><details className="proctor-editor" open><summary>{proctors.length} gözetmen · Listeyi düzenle</summary><p>Gerçek personel kodlarını girin. Aynı kişi öğretim elemanıysa aynı kimlik kodunu kullanın. Yeni gözetmenler seçili periyotlarda müsait kabul edilir.</p><div className="proctor-grid">{proctors.map((p,i)=><div key={i}><input aria-label={'Gözetmen '+(i+1)+' kodu'} value={p} disabled={disabled||!active} onChange={e=>updateProctors(proctors.map((v,j)=>i===j?e.target.value:v))}/><button className="secondary" disabled={disabled||!active} onClick={()=>updateProctors(proctors.filter((_,j)=>i!==j))}>Sil</button></div>)}</div><div className="controls"><button className="secondary" disabled={disabled||!active||proctors.length>=500} onClick={()=>updateProctors([...proctors,''])}>Gözetmen ekle +</button><button className="secondary" disabled={disabled||!active} onClick={()=>setConfig(c=>({...c,proctor_policy:null}))}>Excel listesini geri yükle</button></div><label className="check-field"><input type="checkbox" checked={config.proctor_policy?.respect_availability??true} disabled={disabled||!active} onChange={e=>setConfig(c=>({...c,proctor_policy:{ids:proctors,respect_availability:e.target.checked}}))}/> Mevcut gözetmenlerin Excel müsaitliğini koru</label></details>{active&&!proctorValid&&<p className="planning-warning">En az bir gözetmen tanımlayın; boş veya tekrarlı kod bırakmayın.</p>}<h3>Öğrenci ve kaynak kısıtları</h3><div className="solver-fields">
          <label className="field">Öğrenci başına günlük maksimum sınav adedi<input type="number" min="1" step="1" disabled={disabled} value={config.daily_limit??''} placeholder="Sınırsız" onChange={e=>setConfig({...config,daily_limit:e.target.value===''?null:Number(e.target.value)})}/><small>Boş bırakılırsa sınırsız. ÇAP kayıtları dahil.</small></label>
          <label className="check-field"><input type="checkbox" checked={config.prevent_adjacent??false} disabled={disabled} onChange={e=>setConfig({...config,prevent_adjacent:e.target.checked})}/> Art arda gelen periyotları engelle</label>
          <label className="check-field"><input type="checkbox" checked={config.minimum_conflict_fallback??true} disabled={disabled} onChange={e=>setConfig({...config,minimum_conflict_fallback:e.target.checked})}/> Sıfır çakışma imkânsızsa minimum çakışmalı taslak oluştur</label>
          <label className="field">Salon başına gözetmen<input type="number" min="1" max="20" step="1" disabled={disabled} value={config.proctors_per_room||''} onChange={e=>setConfig({...config,proctors_per_room:Number(e.target.value)})}/></label>
          <label className="field">Çözüm süresi sınırı (saniye)<input type="number" min="1" max="60" step="1" disabled={disabled} value={config.time_limit||''} onChange={e=>setConfig({...config,time_limit:Number(e.target.value)})}/></label>
          </div><div className="solve-action"><span><SymbolIcon name="check"/> Çakışma kontrolü her zaman etkin</span><button className="primary" title={!active?'Önce veri seti seçin':roomList.length===0?'Önce salon ekleyin':'Aynı veri ve ayarlar için önceki geçerli çözüm varsa yeniden açılır.'} disabled={disabled||!active||roomList.length===0||!proctorValid} onClick={()=>void task('Matematiksel model çözülüyor',async()=>{if(!active)return;setResult(null);setMessage('');setDay('all');const solved=await api.solve(active.dataset_id,{...config,calendar:config.calendar||defaultCalendar,room_policy:config.room_policy||sourceRooms(active.capacities),min_gap:0,daily_minutes_limit:null,prevent_adjacent:config.prevent_adjacent??false,minimum_conflict_fallback:config.minimum_conflict_fallback??true});await openEditor(solved);if(solved.reused)setMessage(solved.minimum_conflict?'Önceki minimum çakışmalı taslak yeniden açıldı.':'Aynı veri ve ayarlardaki doğrulanmış çözüm yeniden açıldı.');setResultDate(config.start_date||null);setRuns(await api.runs(active.dataset_id));go('schedule');})}>Takvim oluştur <SymbolIcon name="arrow"/></button></div></div>
        </section>
      </div>
      <section className="panel" id="schedule" hidden={view!=='schedule'}><div className="section-head"><div><div className="eyebrow">04 / TIMETABLE</div><h2>Sınav takvimi</h2></div>{result&&<span className={successful(result.status)?'ok status':'bad status'}>{result.minimum_conflict?(result.minimum_proven?'Minimum çakışma · Taslak':'En iyi bulunan alternatif · Taslak'):statusLabel(result.status)}</span>}</div>
        {!result?<p className="empty">Yeni bir takvim oluşturun veya geçmişten bir çözüm seçin.</p>:!successful(result.status)&&result.status!=='DRAFT'?<div className="error">Doğrulanmış takvim yok. {result.status==='UNKNOWN'?'Süre içinde çözüm bulunamadı; imkânsızlık kanıtlanmadı.':result.reason}
          {result.run_id&&<div className="controls"><button className="secondary" disabled={disabled} onClick={()=>void task('Kısıtlar inceleniyor',async()=>setDiagnostics(await api.diagnostics(result.run_id!)))}>Çözümsüzlük analizi</button></div>}
          {diagnostics&&<div><strong>{diagnostics.proven_infeasible?'Zorunlu bir koşul sağlanamıyor':'Ön kontroller belirli bir neden bulamadı'}</strong>{diagnostics.issues.map((i,n)=><p key={n}>{i.exam?i.exam+': ':''}{i.code==='NO_INSTRUCTOR_WINDOW'?'Öğretim elemanına uygun zaman yok.':i.code==='INSUFFICIENT_SEATS_OR_STAFF'?'Kapasite/gözetmen yetersiz. Gerekli: '+i.required+', üst sınır: '+i.upper_bound+(i.available_rooms!==undefined?' · '+i.available_rooms+' uygun salon ('+i.available_room_seats+' koltuk), '+i.eligible_proctors+' uygun gözetmen, salon başına '+i.proctors_per_room+' gözetmen.':''):i.code==='EXAM_EXCEEDS_DAILY_DURATION'?'Tek sınav '+i.required_minutes+' dakika; günlük sınır '+i.daily_minutes_limit+' dakika.':i.code==='DAILY_DURATION_LIMIT'?i.people+' kişi için toplam '+i.required_minutes+' dakika, '+i.available_days+' gün ve günlük '+i.daily_minutes_limit+' dakika sınırına sığmıyor.':i.code==='DAILY_LIMIT'?i.people+' kişi için '+i.exams+' sınav, '+i.available_days+' gün ve günlük '+i.daily_limit+' sınırı yetersiz.':i.message}</p>)}<p>Bu analiz tüm olası nedenleri kapsamaz.</p></div>}
          </div>:<>
          <div className="controls"><div className="tabs"><button className={tab==='calendar'?'selected':'secondary'} onClick={()=>setTab('calendar')}>Takvim</button><button className={tab==='rooms'?'selected':'secondary'} onClick={()=>setTab('rooms')}>Salon ve gözetmen</button></div>{tab==='rooms'&&<label>Gün <select value={day} onChange={e=>setDay(e.target.value)}><option value="all">Tümü</option>{days.map(d=><option key={d} value={d}>{dateLabel(d)}</option>)}</select></label>}</div>
          {result.run_id&&resultDate&&<div className="controls"><button disabled={disabled||dirty||!successful(result.status)} onClick={()=>{if(window.confirm('Bu takvim kampüs genelindeki önceki yayının yerini alacak. Onaylıyor musunuz?'))void task('Yayımlanıyor',async()=>{await api.publish(result.run_id!);setMessage('Öğrenci ekranına yayımlandı.');});}}>Takvimi yayımla</button><button className="secondary" disabled={disabled||dirty||!successful(result.status)} onClick={()=>void task('Dosya hazırlanıyor',()=>api.download('/runs/'+result.run_id+'/export/xlsx','iess-schedule.xlsx'))}>XLSX indir</button><label className="field">PDF görünümü<select aria-label="PDF görünümü" value={scheduleMode} disabled={disabled} onChange={e=>{setScheduleMode(e.target.value as ScheduleMode);setTab('calendar');}}><option value="week">Haftalık (gün başına periyot tablosu)</option><option value="agenda">Günlük liste</option><option value="room">Salon görünümü</option></select></label><button className="secondary" disabled={disabled||dirty||!successful(result.status)} onClick={()=>void task('PDF hazırlanıyor',()=>api.download('/runs/'+result.run_id+'/export/pdf','iess-'+scheduleMode+'.pdf',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({view:scheduleMode,colors:active?loadColors('iess-colors:'+active.dataset_id):{}})}))}>PDF indir</button></div>}
          {message&&<p role="status">{message}</p>}{dirty&&<p className="notice">Önce taslağı kaydedin. Yayımlama ve dışa aktarma doğrulanmış kayıt gerektirir.</p>}<p className="subtle">{resultDate?'Başlangıç tarihi: '+resultDate:'Göreceli günler. Yayımlamak için başlangıç tarihi girerek yeniden çözün.'}</p>
          {tab==='calendar'&&active?<ScheduleBoard key={active.dataset_id+':'+baseRun} mode={scheduleMode} setMode={setScheduleMode} dataset={active} result={result} windows={editorWindows} rooms={editorRooms} dateLabel={dateLabel} disabled={disabled} dirty={dirty} canUndo={undo.length>0} onMove={(exam,start)=>void task('Taslak doğrulanıyor',()=>moveExam(exam,start))} onUndo={()=>{const last=undo[undo.length-1];if(last){setResult(last);setUndo(u=>u.slice(0,-1));setDirty(undo.length>1);}}} onSave={()=>void task('Taslak kaydediliyor',saveDraft)}/>:<div className="table-wrap"><table><thead><tr><th>Sınav</th><th>Gün / saat</th><th>Salon</th><th>Koltuk</th><th>Gözetmen</th></tr></thead><tbody>{shown.flatMap(r=>Object.entries(r.rooms).map(([room,a])=><tr key={JSON.stringify([r.exam,room])}><td>{r.exam}</td><td>{dateLabel(Math.floor(r.start/1440))} · {timeLabel(r.start)}</td><td>{room}</td><td>{a.seats}</td><td>{a.proctors.join(', ')}</td></tr>))}</tbody></table></div>}
        </>}
      </section>
      <section className="panel" id="history" hidden={view!=='history'}><div className="eyebrow">05 / RUN HISTORY</div><h2>Çözüm geçmişi</h2><div className="table-wrap"><table><thead><tr><th>Çözüm</th><th>Zaman</th><th>Durum</th><th></th></tr></thead><tbody>{runs.map(run=><tr key={run.run_id}><td>{run.run_id.slice(0,8)}</td><td>{new Date(run.created_at).toLocaleString('tr-TR')}</td><td>{statusLabel(run.status)}</td><td><button className="secondary" disabled={disabled} onClick={()=>void task('Çözüm açılıyor',async()=>{const detail=await api.run(run.run_id);setDiagnostics(null);await openEditor({...detail.result,run_id:run.run_id});setConfig({...defaultConfig,...detail.configuration});setResultDate(detail.configuration.start_date||null);setMessage('');setDay('all');go('schedule');})}>Aç</button></td></tr>)}</tbody></table>{!runs.length&&<p className="empty">Henüz kayıtlı çözüm yok.</p>}</div></section>
      <section className="panel" id="audit" hidden={view!=='audit'}><div className="section-head"><div><div className="eyebrow">06 / AUDIT</div><h2>İşlem kayıtları</h2></div><button className="secondary" disabled={disabled} onClick={()=>void task('İşlem kayıtları yükleniyor',async()=>setAudit(await api.audit()))}>Kayıtları getir</button></div><div className="table-wrap"><table><thead><tr><th>Zaman</th><th>Kullanıcı</th><th>İşlem</th><th>Hedef</th></tr></thead><tbody>{audit.map(e=><tr key={e.event_id}><td>{new Date(e.created_at).toLocaleString('tr-TR')}</td><td>{e.actor}</td><td>{e.action}</td><td>{e.target}</td></tr>)}</tbody></table>{!audit.length&&<p>Kayıt yok veya henüz yüklenmedi.</p>}</div></section>
      <footer>IESS · Yerel demo</footer>
    </main>
  </div>;
}
function Student({logout}:{logout:()=>void}){
  const [schedules,setSchedules]=useState<PersonalSchedule[]>([]);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(true);
  useEffect(()=>{api.personal().then(setSchedules).catch(e=>setError(String(e.message||e))).finally(()=>setLoading(false));},[]);
  return <main className="student-view"><header><div><div className="eyebrow">IESS / ÖĞRENCİ PORTALI</div><h1>Sınavlarım</h1><p>Tüm program kayıtlarınız tek kişi kimliğinde birleştirilir.</p></div><button onClick={logout}>Çıkış</button></header>
    {error&&<div className="error" role="alert">{error}</div>}
    <section className="panel"><h2>Yayımlanmış takvim</h2>{loading?<p>Yükleniyor…</p>:!schedules.some(s=>s.exams.length)?<p>Kayıtlı sınav bulunamadı.</p>:schedules.map(s=><div className="table-wrap" key={s.run_id}><table><thead><tr><th>Sınav</th><th>Tarih</th><th>Saat</th><th>Salon</th></tr></thead><tbody>{s.exams.map(e=><tr key={e.exam}><td>{e.exam}</td><td>{e.date}</td><td>{e.start} – {e.end}</td><td>{e.room}</td></tr>)}</tbody></table></div>)}</section></main>;
}
function App(){
  const [session,setSession]=useState<Session|null>(null);
  const [restoring,setRestoring]=useState(()=>!!storedToken());
  const [restoreError,setRestoreError]=useState('');
  const [restoreAttempt,setRestoreAttempt]=useState(0);
  useEffect(()=>onSessionExpired(()=>{setSession(null);setRestoring(false);setRestoreError('');setError('Oturum süreniz doldu. Yeniden giriş yapın.');}),[]);
  useEffect(()=>{
    let cancelled=false;
    const saved=storedToken();
    if(!saved){setRestoring(false);return;}
    setRestoring(true);setRestoreError('');
    api.me().then(account=>{if(!cancelled)setSession({...account,token:saved});}).catch(err=>{
      if(cancelled)return;
      if(err instanceof ApiError&&err.status===401){setToken('');setSession(null);}
      else setRestoreError('Oturum doğrulanamadı. Sunucu bağlantısını kontrol edip tekrar deneyin.');
    }).finally(()=>{if(!cancelled)setRestoring(false);});
    return ()=>{cancelled=true;};
  },[restoreAttempt]);
  const [username,setUsername]=useState('');
  const [password,setPassword]=useState('');
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(false);
  async function login(e:React.FormEvent){e.preventDefault();setLoading(true);setError('');try{const s=await api.login(username,password);setToken(s.token);setSession(s);setPassword('');}catch(err){setError(err instanceof Error?err.message:String(err));}finally{setLoading(false);}}
  async function logout(){try{await api.logout();}catch{/* local session is cleared even if server unavailable */}finally{setToken('');setSession(null);setError('');}}
  if(restoring)return <main className="login"><section className="panel" role="status"><h1>Oturum doğrulanıyor</h1><p>Güvenli oturum kontrolü yapılıyor.</p></section></main>;
  if(restoreError)return <main className="login"><section className="panel"><h1>Bağlantı sorunu</h1><p role="alert">{restoreError}</p><div className="controls"><button onClick={()=>setRestoreAttempt(n=>n+1)}>Tekrar dene</button><button className="secondary" onClick={()=>{setToken('');setSession(null);setRestoreError('');}}>Yeniden giriş yap</button></div></section></main>;
  if(session)return session.role==='admin'?<Admin logout={()=>void logout()}/>:<Student logout={()=>void logout()}/>;
  return <main className="login"><section className="panel"><div className="eyebrow">IESS / EXAM OPERATIONS</div><h1>Oturum aç</h1><p>Üniversite tarafından tanımlanan hesabınızı kullanın.</p><form onSubmit={login}><label className="field">Kullanıcı adı<input required autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)}/></label><label className="field">Şifre<input required type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)}/></label>{error&&<div role="alert" className="error">{error}</div>}<button className="primary" disabled={loading}>{loading?'Giriş yapılıyor…':'Giriş yap'}</button></form><p className="subtle">Yerel prototip · Oturum aynı sekmede korunur.</p></section></main>;
}
createRoot(document.getElementById('root')!).render(<App/>);
