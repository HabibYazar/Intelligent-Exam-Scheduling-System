import type {RoomPolicy,RoomEntry} from './types';
export function sourceRooms(capacities:Record<string,number>|undefined):RoomPolicy{
  return {rooms:Object.entries(capacities||{}).map(([room_id,capacity])=>({room_id,capacity})),respect_availability:true};
}
export function RoomSettings({policy,onChange,disabled,original}:{policy:RoomPolicy;onChange:(p:RoomPolicy)=>void;disabled:boolean;original:RoomPolicy}){
  const update=(rooms:RoomEntry[])=>onChange({...policy,rooms});
  const edit=(i:number,patch:Partial<RoomEntry>)=>update(policy.rooms.map((r,j)=>i===j?{...r,...patch}:r));
  const move=(i:number,d:number)=>{const rooms=[...policy.rooms];[rooms[i],rooms[i+d]]=[rooms[i+d],rooms[i]];update(rooms);};
  return <div>
    <p>Salonları istediğiniz adla ekleyin, sınav kapasitesini girin ve öncelik sırasını belirleyin. İlk sıradaki salon tercih edilir; çakışma ve personel kısıtları önceliklidir.</p>
    <div className="table-wrap room-editor"><table><thead><tr><th>Sıra</th><th>Salon adı</th><th>Kapasite</th><th>Öncelik</th><th></th></tr></thead><tbody>
    {policy.rooms.map((r,i)=><tr key={i}><td>{i+1}</td><td><input aria-label={'Salon '+(i+1)+' adı'} disabled={disabled} value={r.room_id} placeholder="Salon adı" onChange={e=>edit(i,{room_id:e.target.value})}/></td><td><input aria-label={'Salon '+(i+1)+' kapasitesi'} type="number" min="1" max="100000" step="1" disabled={disabled} value={r.capacity||''} onChange={e=>edit(i,{capacity:Number(e.target.value)})}/></td><td><div className="room-order"><button aria-label={'Salon '+(i+1)+' yukarı'} className="secondary" disabled={disabled||i===0} onClick={()=>move(i,-1)}>↑</button><button aria-label={'Salon '+(i+1)+' aşağı'} className="secondary" disabled={disabled||i===policy.rooms.length-1} onClick={()=>move(i,1)}>↓</button></div></td><td><button className="secondary" disabled={disabled} onClick={()=>update(policy.rooms.filter((_,j)=>i!==j))}>Sil</button></td></tr>)}
    </tbody></table></div>
    <div className="controls"><button className="secondary" disabled={disabled||policy.rooms.length>=100} onClick={()=>update([...policy.rooms,{room_id:'',capacity:0}])}>Salon ekle +</button><button className="secondary" disabled={disabled} onClick={()=>onChange(original)}>Excel listesini geri yükle</button></div>
    <label className="check-field"><input type="checkbox" checked={policy.respect_availability} disabled={disabled} onChange={e=>onChange({...policy,respect_availability:e.target.checked})}/> Excel'deki salon müsaitliğini koru (yeni salonlar seçili periyotlarda müsait)</label>
    <p className="subtle">{policy.rooms.length} salon · Toplam {policy.rooms.reduce((n,r)=>n+Math.max(0,r.capacity||0),0)} koltuk / periyot. Ayarlar oluşturulan çözümle kaydedilir.</p>
  </div>;
}
