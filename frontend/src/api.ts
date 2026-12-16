import type {Dataset,Conflicts,Result,Run,RunDetail,Configuration,Session,PersonalSchedule,Diagnostics,AuditEvent,WorkbookInspection,MappingOptions} from './types';
const XLSX='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
const SESSION_KEY='iess:session-token:v1';
export function storedToken():string{
  try{return sessionStorage.getItem(SESSION_KEY)||'';}catch{return '';}
}
let token=storedToken();
let expired:()=>void=()=>{};
export function onSessionExpired(handler:()=>void){expired=handler;return ()=>{expired=()=>{};};}
export function setToken(value:string){
  token=value;
  try{if(value)sessionStorage.setItem(SESSION_KEY,value);else sessionStorage.removeItem(SESSION_KEY);}catch{/* Storage may be unavailable. */}
}
export class ApiError extends Error{
  constructor(message:string,public status:number){super(message);this.name='ApiError';}
}
async function authorized(path:string,init?:RequestInit){
  const current=token;
  const headers=new Headers(init?.headers); if(current)headers.set('Authorization','Bearer '+current);
  const response=await fetch('/api/v1'+path,{...init,headers,cache:'no-store'});
  if(response.status===401&&current&&current===token&&path!=='/auth/login'){
    setToken('');expired();
  }
  return response;
}
async function request<T>(path:string, init?:RequestInit):Promise<T>{
  const response=await authorized(path,init);
  if(!response.ok){
    let message='HTTP '+response.status;
    try{const body=await response.json(); if(typeof body.detail==='string')message=body.detail; else if(body.detail)message=JSON.stringify(body.detail);}catch{/* non-JSON proxy response */}
    throw new ApiError(message,response.status);
  }
  return response.json() as Promise<T>;
}
export const api={
  login:(username:string,password:string)=>request<Session>('/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username,password})}),
  me:()=>request<Pick<Session,'username'|'role'>>('/auth/me'),
  logout:()=>request<{status:string}>('/auth/logout',{method:'POST'}),
  diagnostics:(id:string)=>request<Diagnostics>('/runs/'+id+'/diagnostics'),
  personal:()=>request<PersonalSchedule[]>('/student/schedules'),
  publish:(id:string)=>request<{status:string}>('/runs/'+id+'/publish',{method:'POST'}),
  download:async(path:string,filename:string,init?:RequestInit)=>{
    const response=await authorized(path,init);
    if(!response.ok){let message='Download failed: '+response.status;try{const body=await response.json();if(typeof body.detail==='string')message=body.detail;}catch{/* non-JSON error */}throw new ApiError(message,response.status);}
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
  editor:(id:string)=>request<{windows:[number,number][];capacities:Record<string,number>;room_order:string[]}>('/runs/'+id+'/editor'),
  draft:(id:string,starts:Record<string,number>,save=false)=>request<Result>('/runs/'+id+'/draft',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({starts,save})}),
  solve:(id:string,config:Configuration)=>request<Result>('/datasets/'+id+'/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(config)})
};
