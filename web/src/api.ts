// Versioned review contract; generated OpenAPI client still requires W0 executable validation.
export interface Identity {user:{id:string;display_name:string;role:'reader'|'source_admin'};tenant:{id:string;name:string};csrf_token:string}
export interface Source {provider_kind?:'simulator'|'drive';state:'healthy'|'stale'|'degraded';last_verified_at:string|null;lease_until:string|null;can_ask:boolean;last_success_at?:string|null;active_job_id?:string|null;error_code?:string|null;job?:{id:string;state:string;stage:string}|null}
export interface Job {id:string;kind:'ask'|'sync';state:'queued'|'running'|'succeeded'|'failed'|'canceled';stage:string;updated_at:string;answer_id:string|null;error_code:string|null}
export interface Citation {id:string;number:number;document_title:string;location_label:string}
export interface Claim {text:string;citations:Citation[]}
export type Answer = {id:string;state:'answered';question:string;created_at:string;claims:Claim[];trace_id:string;valid_until:string}|{id:string;state:'abstained';question:string;created_at:string;reason:string;trace_id:string;valid_until:string}|{id:string;state:'unavailable';created_at:string;reason:string}
export interface HistoryItem {id:string;state:Answer['state'];created_at:string;question?:string}
export interface DocumentItem {id:string;title:string;format:'pdf'|'google_doc';version_id:string;indexed_at:string}
export interface DocumentDetail {id:string;title:string;format:string;version_id:string;locations:{location_id:string;label:string}[];source_url?:string}
export interface Location {kind:'page'|'section';label:string;start:number;end:number}
export interface LocationDetail {version_id:string;location:Location;text:string}
export interface Evidence {id:string;number:number;document_id:string;version_id:string;location:Location;quote:string;surrounding_text:string;highlight:{start:number;end:number};source_url?:string}
export interface Page<T> {items:T[];next_cursor:string|null}
export class ApiError extends Error {constructor(public status:number,public code:string,message:string){super(message);this.name='ApiError'}}
export async function request<T>(path:string,options:{method?:string;body?:unknown;csrf?:string;key?:string;signal?:AbortSignal}={}):Promise<T>{
 const headers:Record<string,string>={Accept:'application/json'};
 if(options.body!==undefined)headers['Content-Type']='application/json';
 if(options.csrf)headers['X-CSRF-Token']=options.csrf;
 if(options.key)headers['Idempotency-Key']=options.key;
 const res=await fetch('/api/v1'+path,{method:options.method??'GET',headers,body:options.body===undefined?undefined:JSON.stringify(options.body),credentials:'same-origin',cache:'no-store',signal:options.signal});
 if(!res.ok){const data=await res.json().catch(()=>null);throw new ApiError(res.status,data?.error?.code??'REQUEST_FAILED',data?.error?.message??'The request could not be completed.')}
 if(res.status===204)return undefined as T;
 return res.json() as Promise<T>;
}
export const message=(error:unknown)=>error instanceof ApiError?error.message:'The workspace could not be reached. Check your connection and try again.';
export const date=(value:string|null|undefined)=>value?new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short'}).format(new Date(value)):'Not yet';
export const format=(value:string)=>value==='pdf'?'PDF':'Google Doc';
export const validUntil=(value:string|undefined,now:number)=>!!value&&Date.parse(value)>now;
export function highlight(text:string,start:number,end:number):[string,string,string]{
 const chars=Array.from(text);return [chars.slice(0,start).join(''),chars.slice(start,end).join(''),chars.slice(end).join('')];
}
