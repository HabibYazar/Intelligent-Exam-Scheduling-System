import {useEffect,useMemo,useState} from 'react';
import type {Dataset,Result} from './types';
import {calendarRows,timeLabel} from './calendar';

const palette=[['blue','Mavi'],['green','Yeşil'],['purple','Mor'],['orange','Turuncu'],['pink','Pembe'],['cyan','Turkuaz'],['gold','Sarı'],['slate','Gri']] as const;
const colors=palette.map(p=>p[0]);
type Color=typeof colors[number];
function colorFor(exam:string):Color{
  const prefix=exam.match(/^[A-Za-z]+/)?.[0]||exam;
  const known:Record<string,Color>={CENG:'blue',SENG:'purple',IE:'green',MATH:'orange',EEE:'cyan',ENG:'pink'};
  return known[prefix]||colors[Array.from(prefix).reduce((n,c)=>n+c.charCodeAt(0),0)%colors.length];
}
export function loadColors(key:string):Record<string,Color>{
  try{const raw=JSON.parse(localStorage.getItem(key)||'{}');return Object.fromEntries(Object.entries(raw).filter(([,v])=>colors.includes(v as Color))) as Record<string,Color>;}catch{return {};}
}
export type ScheduleMode='week'|'agenda'|'room';
type Props={mode:ScheduleMode;setMode:(mode:ScheduleMode)=>void;dataset:Dataset;result:Result;windows:[number,number][];rooms:{room_id:string;capacity:number}[];dateLabel:(day:number)=>string;disabled:boolean;dirty:boolean;onMove:(exam:string,start:number)=>void;onUndo:()=>void;onSave:()=>void;canUndo:boolean};
export function ScheduleBoard({mode,setMode,dataset,result,windows,rooms,dateLabel,disabled,dirty,onMove,onUndo,onSave,canUndo}:Props){
  const storageKey='iess-colors:'+dataset.dataset_id;
  const [custom,setCustom]=useState(()=>loadColors(storageKey));
  useEffect(()=>{try{localStorage.setItem(storageKey,JSON.stringify(custom));}catch{/* optional browser storage */}},[storageKey,custom]);
  const [roomDay,setRoomDay]=useState(0);
  const [week,setWeek]=useState(0);
  const [query,setQuery]=useState('');
  const [filter,setFilter]=useState('all');
  const [onlyProblems,setOnlyProblems]=useState(false);
  const [selected,setSelected]=useState('');
  const [editing,setEditing]=useState(false);
  const [dragged,setDragged]=useState('');
  const [target,setTarget]=useState('');
  const rows=calendarRows(result,dataset.durations);
  const days=[...new Set(windows.map(w=>Math.floor(w[0]/1440)))].sort((a,b)=>a-b);
  const weeks=useMemo(()=>{const m=new Map<number,number[]>();for(const d of days){const k=Math.floor(d/7);m.set(k,[...(m.get(k)||[]),d]);}return [...m.values()];},[days.join(',')]);
  const page=Math.min(week,Math.max(0,weeks.length-1));
  const visible=weeks[page]||[];
  const daySet=new Set(visible);
  const slots=[...new Set(windows.filter(w=>daySet.has(Math.floor(w[0]/1440))).map(w=>w[0]%1440))].sort((a,b)=>a-b);
  const validSlots=new Set(windows.map(w=>w[0]));
  const dayIndex=Math.max(0,Math.min(roomDay,days.length-1));
  const selectedDay=days[dayIndex];
  const roomSlots=windows.filter(([a])=>Math.floor(a/1440)===selectedDay).sort((a,b)=>a[0]-b[0]);
  const dayRows=rows.filter(r=>Math.floor(r.start/1440)===selectedDay);
  const affected=new Set(result.conflicting_exams||[]);
  const getColor=(exam:string)=>custom[exam]||colorFor(exam);
  const match=(exam:string)=>{const q=query.toLocaleLowerCase('tr-TR');return (!q||(exam+' '+(dataset.course_names?.[exam]||'')).toLocaleLowerCase('tr-TR').includes(q))&&(filter==='all'||getColor(exam)===filter)&&(!onlyProblems||affected.has(exam));};
  const visibleRows=rows.filter(r=>match(r.exam));
  const card=(r:typeof rows[number])=><button key={r.exam} type="button" data-exam={r.exam} className={'course-chip color-'+getColor(r.exam)+(affected.has(r.exam)?' problem':'')+(selected===r.exam?' chosen':'')} draggable={editing&&!disabled} onDragStart={e=>{e.dataTransfer.setData('text/plain',r.exam);e.dataTransfer.effectAllowed='move';setDragged(r.exam);setSelected(r.exam);setTarget(String(r.start));}} onDragEnd={()=>setDragged('')} onClick={()=>{setSelected(r.exam);setTarget(String(r.start));}} title={r.exam+' · '+(dataset.course_names?.[r.exam]||'')+' · '+Object.keys(r.rooms).join(', ')}><strong>{r.exam}{affected.has(r.exam)?' !':''}</strong><small>{Object.keys(r.rooms).join(', ')} · {Object.values(r.rooms).reduce((n,a)=>n+a.seats,0)} kişi</small></button>;
  const cell=(day:number,t:number)=>{const start=day*1440+t,open=validSlots.has(start),entries=visibleRows.filter(r=>r.start===start);return <td key={day} data-slot={start} className={(open?'slot':'closed')+(entries.some(r=>affected.has(r.exam))?' problem-cell':'')+(editing&&dragged&&open?' droppable':'')} onDragOver={e=>{if(editing&&open&&!disabled){e.preventDefault();e.dataTransfer.dropEffect='move';}}} onDrop={e=>{e.preventDefault();if(editing&&open&&!disabled){const exam=e.dataTransfer.getData('text/plain');if(Object.hasOwn(result.starts,exam))onMove(exam,start);}setDragged('');}}>{entries.map(card)}{open&&entries.length===0&&<span className="empty-slot">—</span>}{!open&&<span className="empty-slot">Kapalı</span>}</td>;};
  const roomCell=(room:{room_id:string;capacity:number},start:number)=>{
    const assigned=dayRows.filter(r=>r.start===start&&Object.hasOwn(r.rooms,room.room_id));
    const shown=assigned.filter(r=>match(r.exam));
    const total=assigned.reduce((n,r)=>n+r.rooms[room.room_id].seats,0);
    const problem=assigned.length>1||assigned.some(r=>affected.has(r.exam));
    return <td key={room.room_id} data-room={room.room_id} data-start={start} className={'room-slot'+(problem?' problem-cell':'')}>
      {shown.map(r=>{const a=r.rooms[room.room_id];return <button key={r.exam} type="button" data-exam={r.exam} data-seats={a.seats} className={'course-chip room-chip color-'+getColor(r.exam)+(affected.has(r.exam)||assigned.length>1?' problem':'')+(selected===r.exam?' chosen':'')} onClick={()=>{setSelected(r.exam);setTarget(String(r.start));}} title={(dataset.course_names?.[r.exam]||r.exam)+(a.proctors.length?' · '+a.proctors.join(', '):'')}>
        <strong>{r.exam}</strong><small>{a.seats} / {room.capacity} kişi</small><progress aria-label={room.room_id+' salon doluluğu'} value={Math.min(a.seats,room.capacity)} max={room.capacity}/></button>;})}
      {!assigned.length&&<span className="empty-slot">Boş</span>}
      {assigned.length>0&&shown.length===0&&<span className="empty-slot">Filtrelendi</span>}
      {assigned.length>1&&<small className="room-conflict">Çakışma · {total} kişi</small>}
    </td>;
  };
  const selectedRow=rows.find(r=>r.exam===selected);
  return <div className={'schedule-board'+(result.status==='DRAFT'?' invalid-board':'')}>
    {result.minimum_conflict&&<div className="minimum-conflict-banner" role="status"><strong>{result.minimum_proven?'Minimum çakışma kanıtlandı':'Süre içinde bulunan en iyi alternatif'}</strong><p>{result.strict_status==='INFEASIBLE'||result.minimum_proven?'Sıfır çakışmalı planın imkânsız olduğu kanıtlandı.':'İlk aramada sıfır çakışmalı çözüm bulunamadı; imkânsızlık kanıtlanmadı.'} {result.conflicting_students} benzersiz öğrenci etkileniyor · {result.student_pair_conflicts} öğrenci-sınav çifti çakışması. {result.minimum_proven?'Bu kısıtlarla daha düşük öğrenci etkisi mümkün değil.':'Minimum olduğu henüz kanıtlanmadı.'} Salon, personel, günlük sınır ve diğer zorunlu kısıtlar korunur. Bu takvim inceleme taslağıdır; yayımlanamaz.</p></div>}
    <div className="board-summary"><div><strong>{rows.length}</strong><span>Sınav</span></div><div><strong>{days.length}</strong><span>Aktif gün</span></div><div><strong>{result.conflicting_students??0}</strong><span>Çakışan öğrenci</span></div><div><strong>{result.status==='DRAFT'?'Taslak':'Geçerli'}</strong><span>Takvim durumu</span></div></div>
    <div className="board-tools"><div className="tabs"><button className={mode==='week'?'selected':'secondary'} onClick={()=>setMode('week')}>Haftalık</button><button className={mode==='agenda'?'selected':'secondary'} onClick={()=>setMode('agenda')}>Günlük liste</button><button className={mode==='room'?'selected':'secondary'} onClick={()=>{if(mode!=='room')setRoomDay(Math.max(0,days.indexOf(visible[0])));setMode('room');}}>Salon görünümü</button></div><input aria-label="Ders ara" placeholder="Ders kodu veya adı" value={query} onChange={e=>setQuery(e.target.value)}/><select aria-label="Renk filtresi" value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">Tüm renkler</option>{palette.map(([id,label])=><option key={id} value={id}>{label}</option>)}</select><button className={editing?'selected':'secondary'} disabled={disabled} aria-pressed={editing} onClick={()=>setEditing(v=>!v)}>{editing?'Düzenleme açık':'Manuel düzenle'}</button></div>
    <div className="board-tools week-tools">{mode==='room'?<><button className="secondary" aria-label="Önceki gün" disabled={dayIndex===0} onClick={()=>setRoomDay(dayIndex-1)}>←</button><select aria-label="Salon görünümü günü" value={selectedDay??''} onChange={e=>setRoomDay(days.indexOf(Number(e.target.value)))}>{days.map(d=><option key={d} value={d}>{dateLabel(d)}</option>)}</select><button className="secondary" aria-label="Sonraki gün" disabled={dayIndex>=days.length-1} onClick={()=>setRoomDay(dayIndex+1)}>→</button><span className="subtle">{dayRows.length} sınav · {rooms.length} salon</span></>:<><button className="secondary" disabled={page===0} onClick={()=>setWeek(page-1)}>←</button><strong>{visible.length?dateLabel(visible[0])+' – '+dateLabel(visible[visible.length-1]):'Periyot yok'}</strong><button className="secondary" disabled={page>=weeks.length-1} onClick={()=>setWeek(page+1)}>→</button></>}<label className="check-field"><input type="checkbox" checked={onlyProblems} onChange={e=>setOnlyProblems(e.target.checked)}/> Yalnızca sorunlular</label></div>
    {editing&&<div className="notice">{mode==='room'?'Bu görünüm salon dağılımını gösterir. Saati değiştirmek için ders ayrıntısındaki hedef periyodu seçin veya haftalık görünüme geçin.':'Dersi istediğiniz açık periyoda sürükleyin. Çakışmalar taşımayı engellemez; geçersiz taslak yayımlanamaz.'}</div>}
    <div className={mode==='room'?'board-layout room-board-layout':'board-layout'}>
    <div className="board-calendar">
    {mode==='room'?<div className="room-grid-section"><div className="timetable-wrap"><table className="timetable room-timetable" aria-label="Salon dağılımı"><thead><tr><th scope="col">Saat</th>{rooms.map(r=><th scope="col" key={r.room_id} data-room-header={r.room_id}>{r.room_id}<small>{r.capacity} koltuk</small></th>)}</tr></thead><tbody>{roomSlots.map(([a,b])=><tr key={a}><th scope="row">{timeLabel(a)}<small>{b%1440===0?'24:00':timeLabel(b)}</small></th>{rooms.map(r=>roomCell(r,a))}</tr>)}</tbody></table></div><p className="subtle">Aynı ders birden fazla salonda görünüyorsa sınav aynı saatte yapılır. Her hücre o salona ayrılan öğrenci sayısını gösterir. Boş, o saatte sınav atanmadığı anlamına gelir.</p></div>:mode==='week'?<div className="timetable-wrap"><table className="timetable compact-timetable"><thead><tr><th>Saat</th>{visible.map(d=><th key={d}>{dateLabel(d)}<small>{rows.filter(r=>Math.floor(r.start/1440)===d).length} sınav</small></th>)}</tr></thead><tbody>{slots.map(t=><tr key={t}><th>{timeLabel(t)}</th>{visible.map(d=>cell(d,t))}</tr>)}</tbody></table></div>:<div className="agenda">{visible.map(d=><section key={d}><h3>{dateLabel(d)}</h3>{slots.filter(t=>validSlots.has(d*1440+t)).map(t=><div key={t} className={'agenda-slot'+(visibleRows.some(r=>r.start===d*1440+t&&affected.has(r.exam))?' problem-cell':'')} onDragOver={e=>{if(editing&&!disabled)e.preventDefault();}} onDrop={e=>{e.preventDefault();const exam=e.dataTransfer.getData('text/plain');if(editing&&!disabled&&Object.hasOwn(result.starts,exam))onMove(exam,d*1440+t);setDragged('');}}><strong>{timeLabel(t)}</strong><div>{visibleRows.filter(r=>r.start===d*1440+t).map(card)}{!visibleRows.some(r=>r.start===d*1440+t)&&<span className="empty-slot">Boş</span>}</div></div>)}</section>)}</div>}
    </div>
    <aside className="board-detail">
      <h3>Ders ayrıntısı</h3>
      {selectedRow?<><strong className="detail-code">{selectedRow.exam}</strong><p>{dataset.course_names?.[selectedRow.exam]||''}</p><p>{dateLabel(Math.floor(selectedRow.start/1440))} · {timeLabel(selectedRow.start)}–{timeLabel(selectedRow.end)}</p><p>{Object.keys(selectedRow.rooms).join(', ')} · {Object.values(selectedRow.rooms).reduce((n,a)=>n+a.seats,0)} öğrenci</p><p>Öğretim elemanı: {dataset.instructors[selectedRow.exam]}</p><h3>Ders rengi</h3><div className="color-palette">{palette.map(([id,label])=><button key={id} className={'swatch color-'+id+(getColor(selectedRow.exam)===id?' picked':'')} aria-label={label} title={label} onClick={()=>setCustom(c=>({...c,[selectedRow.exam]:id}))}>{getColor(selectedRow.exam)===id?'✓':''}</button>)}</div><button className="secondary" onClick={()=>setCustom(c=>{const n={...c};delete n[selectedRow.exam];return n;})}>Otomatik renk</button>
      {editing&&<><label className="field">Hedef periyot<select value={target||String(selectedRow.start)} onChange={e=>setTarget(e.target.value)}>{windows.map(([a])=><option key={a} value={a}>{dateLabel(Math.floor(a/1440))} · {timeLabel(a)}</option>)}</select></label><button disabled={disabled} onClick={()=>onMove(selectedRow.exam,Number(target||selectedRow.start))}>Dersi taşı</button></>}</>:<p>Renk vermek veya ayrıntıları görmek için bir ders seçin.</p>}
      <div className={'issue-panel'+(result.status==='DRAFT'?' issues-danger':'')} role="status"><h3>Doğrulama</h3>{result.issues?.length?<><strong>{result.conflicting_students||0} çakışan öğrenci</strong><ul>{result.issues.map((i,n)=><li key={n}>{i.message}</li>)}</ul></>:<p>{result.status==='DRAFT'?'Taslak geçersiz.':'Çakışma bulunmadı.'}</p>}</div>
    </aside></div>
    {(dirty||editing)&&<div className="draft-actions"><span>{dirty?'Kaydedilmemiş değişiklikler':'Manuel düzenleme'}</span><button className="secondary" disabled={disabled||!canUndo} onClick={onUndo}>Geri al</button><button disabled={disabled||!dirty} onClick={onSave}>Taslağı kaydet</button></div>}
  </div>;
}
