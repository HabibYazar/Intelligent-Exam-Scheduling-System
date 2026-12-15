import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {api,setToken} from './api';
import {calendarRows,dayLabel,timeLabel,successful} from './calendar';
import type {Dataset,Conflicts,Run,Result,Configuration,Session,PersonalSchedule,Diagnostics,AuditEvent} from './types';
import './style.css';
import {CalendarSettings,defaultCalendar} from './CalendarSettings';
import {RoomSettings,sourceRooms} from './RoomSettings';

const defaultConfig:Configuration={daily_limit:2,daily_minutes_limit:null,min_gap:0,prevent_adjacent:false,calendar:defaultCalendar,proctors_per_room:1,time_limit:30};
const statusLabel=(s:string)=>(({OPTIMAL:'Optimal',FEASIBLE:'Geçerli',INFEASIBLE:'Çözümsüz',UNKNOWN:'Sonuç belirsiz',VALIDATION_FAILED:'Doğrulama başarısız',MODEL_INVALID:'Model geçersiz'} as Record<string,string>)[s]||s);
function Admin({logout}:{logout:()=>void}){
  const [datasets,setDatasets]=useState<Dataset[]>([]);
  const [active,setActive]=useState<Dataset|null>(null);
  const [conflicts,setConflicts]=useState<Conflicts|null>(null);
  const [runs,setRuns]=useState<Run[]>([]);
  const [result,setResult]=useState<Result|null>(null);
  const [config,setConfig]=useState<Configuration>(defaultConfig);
  const [busy,setBusy]=useState('');
  const [error,setError]=useState('');
  const [tab,setTab]=useState<'calendar'|'rooms'>('calendar');
  const [file,setFile]=useState<File|null>(null);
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
  async function select(d:Dataset){
    setActive(d);setConfig(c=>({...c,room_policy:null}));setDiagnostics(null);setResult(null);setResultDate(null);setMessage('');setConflicts(null);setRuns([]);setDay('all');
    const [c,h]=await Promise.all([api.conflicts(d.dataset_id),api.runs(d.dataset_id)]);
    setConflicts(c);setRuns(h);
  }
  async function refresh(){const list=await api.datasets();setDatasets(list);return list;}
  useEffect(()=>{void task('Veriler yükleniyor',async()=>{const list=await refresh();if(list.length)await select(list[0]);});},[]);
  const disabled=!!busy;
  const rows=active&&result?calendarRows(result,active.durations):[];
  const days=[...new Set(rows.map(r=>Math.floor(r.start/1440)))];
  const shown=rows.filter(r=>day==='all'||String(Math.floor(r.start/1440))===day);
  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><span className="mark">I</span><div><strong>IESS</strong><small>EXAM OPERATIONS</small></div></div>
      <div className="nav-label">ÇALIŞMA ALANI</div>
      <nav><a href="#overview">01 &nbsp; Genel bakış</a><a href="#data">02 &nbsp; Veri yönetimi</a><a href="#rooms">Salon yönetimi</a><a href="#conflicts">03 &nbsp; Çakışma analizi</a><a href="#settings">04 &nbsp; Optimizasyon</a><a href="#schedule">05 &nbsp; Sınav takvimi</a><a href="#history">06 &nbsp; Çözüm geçmişi</a><a href="#audit">07 &nbsp; İşlem kayıtları</a></nav>
      <div className="side-note"><span className="dot"/> Yerel prototip<br/><small>Sadece sentetik veriler. Yerel yönetici hesabı.</small></div>
    </aside>
    <main>
      <header id="overview"><div><div className="eyebrow">AKADEMİK PLANLAMA / KONTROL MERKEZİ</div><h1>Sınav planlama</h1><p>Öğrenci kimliği merkezli, kaynakları dikkate alan sınav takvimi.</p></div><div className="controls"><span className="tag">CP-SAT · MVP 1.0</span><button className="secondary" disabled={disabled} onClick={logout}>Çıkış</button></div></header>
      <div className="notice" role="status">{busy||'Öğrenci çakışmalarına izin verilmez. Takvimler yönetici onayıyla öğrenci ekranına yayımlanır.'}</div>
      {error&&<div className="error" role="alert">{error}<button onClick={()=>setError('')}>Kapat</button></div>}
      <section className="metrics" aria-label="Veri istatistikleri">
        {[['Benzersiz öğrenci',active?.people],['Okul numarası',active?.registrations],['Çoklu kayıtlı kişi',active?.multi_registration_people],['Sınav',active?.exams],['Potansiyel çakışma çifti',conflicts?.conflict_pair_count]].map(([label,value])=><article key={label}><small>{label}</small><strong>{value??'—'}</strong></article>)}
      </section>
      <section className="panel" id="data"><div className="section-head"><div><div className="eyebrow">01 / DATASET</div><h2>Veri yönetimi</h2></div><button className="secondary" disabled={disabled} onClick={()=>void task("Şablon indiriliyor",()=>api.download("/datasets/template","iess-template.xlsx"))}>Excel şablonu indir ↓</button></div>
        <p>Yedi sayfalı XLSX şablonunu kullanın. Kişi ve okul numarası alanları metin olmalıdır.</p>
        <div className="controls"><input aria-label="Excel dosyası" type="file" accept=".xlsx" disabled={disabled} onChange={e=>setFile(e.target.files?.[0]??null)}/><button disabled={disabled||!file} onClick={()=>void task('Excel doğrulanıyor',async()=>{if(!file)return;const d=await api.upload(file);await refresh();await select(d);setFile(null);})}>Veriyi aktar</button><button className="secondary" disabled={disabled} onClick={()=>void task('Demo oluşturuluyor',async()=>{const d=await api.demo();await refresh();await select(d);})}>Sentetik demo oluştur</button></div>
        <label className="field">Kayıtlı veri seti<select disabled={disabled} value={active?.dataset_id||''} onChange={e=>{const d=datasets.find(v=>v.dataset_id===e.target.value);if(d)void task('Veri seti açılıyor',()=>select(d));}}><option value="">Veri seti seçin</option>{datasets.map(d=><option key={d.dataset_id} value={d.dataset_id}>{d.dataset_id.slice(0,8)} · {d.exams} sınav · {d.people} kişi</option>)}</select></label>
        {active&&<button className="secondary" disabled={disabled} onClick={()=>{if(window.confirm('Bu veri seti ve tüm çözüm geçmişi kalıcı olarak silinsin mi? Aktif yayımlanmış takvim silinemez.'))void task('Veri seti siliniyor',async()=>{await api.deleteDataset(active.dataset_id);setActive(null);setResult(null);setResultDate(null);setConflicts(null);setRuns([]);setDiagnostics(null);setMessage('');const list=await refresh();if(list.length)await select(list[0]);});}}>Aktif olmayan veri setini sil</button>}
      </section>
      <section className="panel" id="rooms"><div className="eyebrow">RESOURCE / ROOMS</div><h2>Salon yönetimi</h2><RoomSettings original={sourceRooms(active?.capacities)} policy={config.room_policy||sourceRooms(active?.capacities)} onChange={room_policy=>setConfig(c=>({...c,room_policy}))} disabled={disabled||!active}/></section>
      <div className="split">
        <section className="panel" id="conflicts"><div className="eyebrow">02 / CONFLICT GRAPH</div><h2>Çakışma analizi</h2><p>Ortak öğrencisi olan sınav çiftleri. Bunlar planlanmış çakışmalar değil, önlenmesi gereken olası çakışmalardır.</p><div className="table-wrap"><table><thead><tr><th>Sınav A</th><th>Sınav B</th><th>Ortak kişi</th></tr></thead><tbody>{conflicts?.top_pairs.map(p=><tr key={JSON.stringify([p.exam_a,p.exam_b])}><td>{p.exam_a}</td><td>{p.exam_b}</td><td><span className="count">{p.shared_people}</span></td></tr>)}</tbody></table>{!conflicts?.top_pairs.length&&<p className="empty">Gösterilecek sınav çifti yok.</p>}</div></section>
        <section className="panel" id="settings"><div className="eyebrow">03 / SOLVER</div><h2>Optimizasyon ayarları</h2><div className="lock">✓ Zorunlu: sıfır öğrenci, salon ve personel çakışması</div><CalendarSettings start={config.start_date||''} onStart={v=>setConfig({...config,start_date:v||null})} policy={config.calendar||defaultCalendar} onChange={calendar=>setConfig({...config,calendar})} disabled={disabled}/>
          <h3>Öğrenci ve kaynak kısıtları</h3>
          <label className="field">Öğrenci başına günlük maksimum sınav adedi<input type="number" min="1" step="1" disabled={disabled} value={config.daily_limit??''} placeholder="Sınırsız" onChange={e=>setConfig({...config,daily_limit:e.target.value===''?null:Number(e.target.value)})}/><small>Boş bırakılırsa sınırsız. ÇAP kayıtları dahil.</small></label>
          <label className="check-field"><input type="checkbox" checked={config.prevent_adjacent??false} disabled={disabled} onChange={e=>setConfig({...config,prevent_adjacent:e.target.checked})}/> Art arda gelen periyotları engelle</label>
          <label className="field">Salon başına gözetmen<input type="number" min="1" max="20" step="1" disabled={disabled} value={config.proctors_per_room||''} onChange={e=>setConfig({...config,proctors_per_room:Number(e.target.value)})}/></label>
          <label className="field">Çözüm süresi sınırı (saniye)<input type="number" min="1" max="60" step="1" disabled={disabled} value={config.time_limit||''} onChange={e=>setConfig({...config,time_limit:Number(e.target.value)})}/></label>
          <button className="primary" disabled={disabled||!active} onClick={()=>void task('Matematiksel model çözülüyor',async()=>{if(!active)return;setResult(null);setMessage('');setDay('all');const solved=await api.solve(active.dataset_id,{...config,calendar:config.calendar||defaultCalendar,room_policy:config.room_policy||sourceRooms(active.capacities),min_gap:0,daily_minutes_limit:null,prevent_adjacent:config.prevent_adjacent??false});setResult(solved);setResultDate(config.start_date||null);setRuns(await api.runs(active.dataset_id));})}>Takvim oluştur →</button>
        </section>
      </div>
      <section className="panel" id="schedule"><div className="section-head"><div><div className="eyebrow">04 / TIMETABLE</div><h2>Sınav takvimi</h2></div>{result&&<span className={successful(result.status)?'ok status':'bad status'}>{statusLabel(result.status)}</span>}</div>
        {!result?<p className="empty">Yeni bir takvim oluşturun veya geçmişten bir çözüm seçin.</p>:!successful(result.status)?<div className="error">Doğrulanmış takvim yok. {result.status==='UNKNOWN'?'Süre içinde çözüm bulunamadı; imkânsızlık kanıtlanmadı.':result.reason}
          {result.run_id&&<div className="controls"><button className="secondary" disabled={disabled} onClick={()=>void task('Kısıtlar inceleniyor',async()=>setDiagnostics(await api.diagnostics(result.run_id!)))}>Çözümsüzlük analizi</button></div>}
          {diagnostics&&<div><strong>{diagnostics.proven_infeasible?'Zorunlu bir koşul sağlanamıyor':'Ön kontroller belirli bir neden bulamadı'}</strong>{diagnostics.issues.map((i,n)=><p key={n}>{i.exam?i.exam+': ':''}{i.code==='NO_INSTRUCTOR_WINDOW'?'Öğretim elemanına uygun zaman yok.':i.code==='INSUFFICIENT_SEATS_OR_STAFF'?'Kapasite/gözetmen yetersiz. Gerekli: '+i.required+', üst sınır: '+i.upper_bound:i.code==='EXAM_EXCEEDS_DAILY_DURATION'?'Tek sınav '+i.required_minutes+' dakika; günlük sınır '+i.daily_minutes_limit+' dakika.':i.code==='DAILY_DURATION_LIMIT'?i.people+' kişi için toplam '+i.required_minutes+' dakika, '+i.available_days+' gün ve günlük '+i.daily_minutes_limit+' dakika sınırına sığmıyor.':i.code==='DAILY_LIMIT'?i.people+' kişi için '+i.exams+' sınav, '+i.available_days+' gün ve günlük '+i.daily_limit+' sınırı yetersiz.':i.message}</p>)}<p>Bu analiz tüm olası nedenleri kapsamaz.</p></div>}
          </div>:<>
          <div className="controls"><div className="tabs"><button className={tab==='calendar'?'selected':'secondary'} onClick={()=>setTab('calendar')}>Takvim</button><button className={tab==='rooms'?'selected':'secondary'} onClick={()=>setTab('rooms')}>Salon ve gözetmen</button></div><label>Gün <select value={day} onChange={e=>setDay(e.target.value)}><option value="all">Tümü</option>{days.map(d=><option key={d} value={d}>{dateLabel(d)}</option>)}</select></label></div>
          {result.run_id&&resultDate&&<div className="controls"><button disabled={disabled} onClick={()=>{if(window.confirm('Bu takvim kampüs genelindeki önceki yayının yerini alacak. Onaylıyor musunuz?'))void task('Yayımlanıyor',async()=>{await api.publish(result.run_id!);setMessage('Öğrenci ekranına yayımlandı.');});}}>Takvimi yayımla</button>{(['xlsx','pdf'] as const).map(f=><button key={f} className="secondary" disabled={disabled} onClick={()=>void task('Dosya hazırlanıyor',()=>api.download('/runs/'+result.run_id+'/export/'+f,'iess-schedule.'+f))}>{f.toUpperCase()} indir</button>)}</div>}
          {message&&<p role="status">{message}</p>}<p className="subtle">{resultDate?'Başlangıç tarihi: '+resultDate:'Göreceli günler. Yayımlamak için başlangıç tarihi girerek yeniden çözün.'}</p>
          {tab==='calendar'?<div className="calendar">{days.filter(d=>day==='all'||String(d)===day).map(d=><div className="day" key={d}><h3>{dateLabel(d)}</h3>{shown.filter(r=>Math.floor(r.start/1440)===d).map(r=><article className="exam" key={r.exam}><small>{timeLabel(r.start)} – {r.end%1440===0?'24:00':timeLabel(r.end)}</small><strong>{r.exam}</strong><span>{Object.keys(r.rooms).join(', ')}</span><span>Öğretim elemanı: {active?.instructors[r.exam]}</span></article>)}</div>)}</div>:<div className="table-wrap"><table><thead><tr><th>Sınav</th><th>Gün / saat</th><th>Salon</th><th>Koltuk</th><th>Gözetmen</th></tr></thead><tbody>{shown.flatMap(r=>Object.entries(r.rooms).map(([room,a])=><tr key={JSON.stringify([r.exam,room])}><td>{r.exam}</td><td>{dateLabel(Math.floor(r.start/1440))} · {timeLabel(r.start)}</td><td>{room}</td><td>{a.seats}</td><td>{a.proctors.join(', ')}</td></tr>))}</tbody></table></div>}
        </>}
      </section>
      <section className="panel" id="history"><div className="eyebrow">05 / RUN HISTORY</div><h2>Çözüm geçmişi</h2><div className="table-wrap"><table><thead><tr><th>Çözüm</th><th>Zaman</th><th>Durum</th><th></th></tr></thead><tbody>{runs.map(run=><tr key={run.run_id}><td>{run.run_id.slice(0,8)}</td><td>{new Date(run.created_at).toLocaleString('tr-TR')}</td><td>{statusLabel(run.status)}</td><td><button className="secondary" disabled={disabled} onClick={()=>void task('Çözüm açılıyor',async()=>{const detail=await api.run(run.run_id);setDiagnostics(null);setResult({...detail.result,run_id:run.run_id});setConfig(detail.configuration);setResultDate(detail.configuration.start_date||null);setMessage('');setDay('all');})}>Aç</button></td></tr>)}</tbody></table>{!runs.length&&<p className="empty">Henüz kayıtlı çözüm yok.</p>}</div></section>
      <section className="panel" id="audit"><div className="section-head"><div><div className="eyebrow">06 / AUDIT</div><h2>İşlem kayıtları</h2></div><button className="secondary" disabled={disabled} onClick={()=>void task('İşlem kayıtları yükleniyor',async()=>setAudit(await api.audit()))}>Kayıtları getir</button></div><div className="table-wrap"><table><thead><tr><th>Zaman</th><th>Kullanıcı</th><th>İşlem</th><th>Hedef</th></tr></thead><tbody>{audit.map(e=><tr key={e.event_id}><td>{new Date(e.created_at).toLocaleString('tr-TR')}</td><td>{e.actor}</td><td>{e.action}</td><td>{e.target}</td></tr>)}</tbody></table>{!audit.length&&<p>Kayıt yok veya henüz yüklenmedi.</p>}</div></section>
      <footer>IESS · Intelligent Exam Scheduling System / Local development</footer>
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
  const [username,setUsername]=useState('');
  const [password,setPassword]=useState('');
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(false);
  async function login(e:React.FormEvent){e.preventDefault();setLoading(true);setError('');try{const s=await api.login(username,password);setToken(s.token);setSession(s);setPassword('');}catch(err){setError(err instanceof Error?err.message:String(err));}finally{setLoading(false);}}
  async function logout(){try{await api.logout();}catch{/* local session is cleared even if server unavailable */}finally{setToken('');setSession(null);setError('');}}
  if(session)return session.role==='admin'?<Admin logout={()=>void logout()}/>:<Student logout={()=>void logout()}/>;
  return <main className="login"><section className="panel"><div className="eyebrow">IESS / EXAM OPERATIONS</div><h1>Oturum aç</h1><p>Üniversite tarafından tanımlanan hesabınızı kullanın.</p><form onSubmit={login}><label className="field">Kullanıcı adı<input required autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)}/></label><label className="field">Şifre<input required type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)}/></label>{error&&<div role="alert" className="error">{error}</div>}<button className="primary" disabled={loading}>{loading?'Giriş yapılıyor…':'Giriş yap'}</button></form><p className="subtle">Yerel prototip · Oturum yenilemede tekrar giriş gerekir.</p></section></main>;
}
createRoot(document.getElementById('root')!).render(<App/>);
