import type {Dataset,Conflicts,Result,Run,RunDetail,Configuration,Session,PersonalSchedule,Diagnostics,AuditEvent,WorkbookInspection,MappingOptions} from './types';
const XLSX='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
let token='';
export function setToken(value:string){token=value;}
async function authorized(path:string,init?:RequestInit){
  const headers=new Headers(init?.headers); if(token)headers.set('Authorization','Bearer '+token);
  return fetch('/api/v1'+path,{...init,headers,cache:'no-store'});
}
async function request<T>(path:string, init?:RequestInit):Promise<T>{
  const response=await authorized(path,init);
  if(!response.ok){
    let message='HTTP '+response.status;
    try{const body=await response.json(); if(typeof body.detail==='string')message=body.detail; else if(body.detail)message=JSON.stringify(body.detail);}catch{/* non-JSON proxy response */}
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}
export const api={
  login:(username:string,password:string)=>request<Session>('/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username,password})}),
  logout:()=>request<{status:string}>('/auth/logout',{method:'POST'}),
  diagnostics:(id:string)=>request<Diagnostics>('/runs/'+id+'/diagnostics'),
  personal:()=>request<PersonalSchedule[]>('/student/schedules'),
  publish:(id:string)=>request<{status:string}>('/runs/'+id+'/publish',{method:'POST'}),
  download:async(path:string,filename:string)=>{
    const response=await authorized(path);
    if(!response.ok)throw new Error('Download failed: '+response.status);
    const url=URL.createObjectURL(await response.blob());
    const a=document.createElement('a');a.href=url;a.download=filename;a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  },
  audit:()=>request<AuditEvent[]>('/admin/audit'),
  deleteDataset:(id:string)=>request<{status:string}>('/datasets/'+id,{method:'DELETE'}),
  datasets:()=>request<Dataset[]>('/datasets'),
  demo:()=>request<Dataset>('/datasets/demo',{method:'POST'}),
  inspect:(file:File)=>request<WorkbookInspection>('/datasets/inspect',{method:'POST',headers:{'Content-Type':XLSX},body:file}),
  mappedImport:(file:File,options:MappingOptions)=>{
    const meta=new TextEncoder().encode(JSON.stringify(options));
    const prefix=new ArrayBuffer(4);new DataView(prefix).setUint32(0,meta.byteLength);
    const body=new Blob([prefix,meta,file],{type:'application/octet-stream'});
    return request<Dataset>('/datasets/mapped-import',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body});
  },
  upload:(file:File)=>request<Dataset>('/datasets/import',{method:'POST',headers:{'Content-Type':XLSX},body:file}),
  conflicts:(id:string)=>request<Conflicts>('/datasets/'+id+'/conflicts'),
  runs:(id:string)=>request<Run[]>('/datasets/'+id+'/runs'),
  run:(id:string)=>request<RunDetail>('/runs/'+id),
  editor:(id:string)=>request<{windows:[number,number][]}>('/runs/'+id+'/editor'),
  draft:(id:string,starts:Record<string,number>,save=false)=>request<Result>('/runs/'+id+'/draft',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({starts,save})}),
  solve:(id:string,config:Configuration)=>request<Result>('/datasets/'+id+'/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(config)})
};
