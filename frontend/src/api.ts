import type {Dataset,Conflicts,Result,Run,RunDetail,Configuration} from './types';
const XLSX='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
async function request<T>(path:string, init?:RequestInit):Promise<T>{
  const response=await fetch('/api/v1'+path,init);
  if(!response.ok){
    let message='HTTP '+response.status;
    try{const body=await response.json(); if(typeof body.detail==='string')message=body.detail; else if(body.detail)message=JSON.stringify(body.detail);}catch{/* non-JSON proxy response */}
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}
export const api={
  datasets:()=>request<Dataset[]>('/datasets'),
  demo:()=>request<Dataset>('/datasets/demo',{method:'POST'}),
  upload:(file:File)=>request<Dataset>('/datasets/import',{method:'POST',headers:{'Content-Type':XLSX},body:file}),
  conflicts:(id:string)=>request<Conflicts>('/datasets/'+id+'/conflicts'),
  runs:(id:string)=>request<Run[]>('/datasets/'+id+'/runs'),
  run:(id:string)=>request<RunDetail>('/runs/'+id),
  solve:(id:string,config:Configuration)=>request<Result>('/datasets/'+id+'/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(config)})
};
