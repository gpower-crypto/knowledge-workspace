"""Knowledge Workspace same-origin API; local simulator profile."""
import time
import uuid
import hashlib
import hmac
import base64
import json
from datetime import datetime,timezone,timedelta
from contextlib import asynccontextmanager
from fastapi import FastAPI,Request,Response,HTTPException,Header
from fastapi.responses import JSONResponse,RedirectResponse
from fastapi.exceptions import RequestValidationError
from server.settings import settings
from server.db import tx,one,rows,execute
from server.contracts import Login,Question
from server.access import actor,login,require_csrf,fresh,ELIGIBLE,hash_token
from server.jobs import enqueue
from server.drive_runtime import reader_scope
from server.oauth import router as oauth_router
from server.answers import answer_visible,citation_items,citation_detail

@asynccontextmanager
async def lifespan(app):
    settings.validate()
    yield

app=FastAPI(title="Knowledge Workspace",version="1.0",lifespan=lifespan)
P="/api/v1"
app.include_router(oauth_router,prefix=P)
MESSAGES={"SOURCE_UNAVAILABLE":"Source verification is unavailable. Try again after synchronization.","NOT_FOUND":"This resource is unavailable.","SESSION_REQUIRED":"Please sign in again.","INVALID_CREDENTIALS":"Incorrect username or password.","QUESTION_IN_PROGRESS":"A question is already in progress.","IDEMPOTENCY_MISMATCH":"The request key was already used.","RATE_LIMIT":"Too many requests. Try again shortly.","CSRF_REQUIRED":"Request could not be verified."}
@app.middleware("http")
async def headers(request,call_next):
    request.state.request_id=str(uuid.uuid4())
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Request-ID"]=request.state.request_id
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    return response

def error(request,code,status):
    return JSONResponse({"error":{"code":code,"message":MESSAGES.get(code,"The request could not be completed."),"retryable":status in (429,503)},"request_id":getattr(request.state,"request_id","unavailable")},status_code=status,headers={"Retry-After":"60"} if status==429 else {})
@app.exception_handler(HTTPException)
async def http_error(request,exc):
    return error(request,exc.detail if isinstance(exc.detail,str) else "REQUEST_FAILED",exc.status_code)
@app.exception_handler(RequestValidationError)
async def validation_error(request,exc): return error(request,"VALIDATION_ERROR",422)
@app.exception_handler(Exception)
async def internal_error(request,exc): return error(request,"INTERNAL_ERROR",500)

def user(req): return actor(req.cookies.get("kw_session"))
def mut(req):
    u=user(req); require_csrf(u,req.headers.get("X-CSRF-Token"))
    if req.headers.get("Origin") and req.headers["Origin"]!=settings.origin: raise HTTPException(403,"CSRF_REQUIRED")
    return u
def admin(u):
    if u["role"]!="source_admin": raise HTTPException(403,"FORBIDDEN")
def identity(u): return {"user":{"id":u["id"],"display_name":u["display_name"],"role":u["role"]},"tenant":{"id":u["tenant_id"],"name":u["tenant_name"]},"csrf_token":u["csrf"]}
def key(value):
    if not value or len(value)>100: raise HTTPException(422,"IDEMPOTENCY_KEY_REQUIRED")
    return value
def id_or_404(value):
    try: return str(uuid.UUID(value))
    except (ValueError,TypeError): raise HTTPException(404,"NOT_FOUND")
def job_summary(j):
    return {"id":j["id"],"kind":j["kind"],"state":j["state"],"stage":j["stage"],"updated_at":j["updated_at"],"answer_id":j["id"] if j["kind"]=="ask" and j["state"]=="succeeded" else None,"error_code":j["error_code"]}
def get_job(c,u,id):
    j=one(c,"SELECT * FROM job WHERE tenant_id=:t AND id=:id AND ((kind='ask' AND user_id=:u) OR (kind='sync' AND :admin))",t=u["tenant_id"],id=id_or_404(id),u=u["id"],admin=u["role"]=="source_admin")
    if not j: raise HTTPException(404,"NOT_FOUND")
    return j
def get_answer(c,u,id):
    a=one(c,"SELECT * FROM answer WHERE tenant_id=:t AND user_id=:u AND id=:id",t=u["tenant_id"],u=u["id"],id=id_or_404(id))
    if not a: raise HTTPException(404,"NOT_FOUND")
    return a

# Cursor contains no protected text; HMAC binds it to user, tenant, route and query.
def encode_cursor(u,route,value,q=""):
    raw=json.dumps([str(u["tenant_id"]),str(u["id"]),route,q,value],separators=(",",":")).encode()
    sig=hmac.digest(settings.session_secret.encode(),raw,"sha256")
    return base64.urlsafe_b64encode(sig+raw).decode()
def decode_cursor(u,route,value,q=""):
    if not value: return None
    try:
        data=base64.urlsafe_b64decode(value.encode()); sig,raw=data[:32],data[32:]
        if not hmac.compare_digest(sig,hmac.digest(settings.session_secret.encode(),raw,"sha256")): raise ValueError()
        t,id,r,query,pos=json.loads(raw)
        if [t,id,r,query]!=[str(u["tenant_id"]),str(u["id"]),route,q]: raise ValueError()
        return id_or_404(pos)
    except Exception: raise HTTPException(422,"INVALID_CURSOR")

@app.get("/health/live")
def live(): return {"status":"ok"}
@app.get("/health/ready")
def ready():
    with tx() as c:
        one(c,"SELECT 1")
        if not one(c,"SELECT id FROM worker_health WHERE last_seen>now()-interval '180 seconds' LIMIT 1"): raise HTTPException(503,"WORKER_UNAVAILABLE")
    return {"status":"ok","scope":"database_and_worker_heartbeat"}

# Local-only bounded in-process login throttling; shared-store rate limiting pending.
_login_attempts={}
@app.post(P+"/sessions",status_code=201)
def sessions(body:Login,req:Request,res:Response):
    if settings.profile not in ("local","test"): raise HTTPException(404,"NOT_FOUND")
    if req.headers.get("Origin") and req.headers["Origin"]!=settings.origin: raise HTTPException(403,"CSRF_REQUIRED")
    address=req.client.host if req.client else "unknown"; now=time.monotonic()
    if len(_login_attempts)>1000: _login_attempts.clear()
    attempts=[x for x in _login_attempts.get(address,[]) if now-x<60]
    if len(attempts)>=10: raise HTTPException(429,"RATE_LIMIT")
    _login_attempts[address]=attempts+[now]
    token,csrf=login(body.username,body.password)
    res.set_cookie("kw_session",token,httponly=True,secure=settings.profile=="production",samesite="lax",max_age=28800,path="/")
    return identity(actor(token))
@app.get(P+"/session")
def session(req:Request): return identity(user(req))
@app.delete(P+"/session",status_code=204)
def logout(req:Request):
    u=mut(req)
    with tx(u["tenant_id"]) as c:
        execute(c,"DELETE FROM session WHERE id=:id AND tenant_id=:t",id=u["session_id"],t=u["tenant_id"])
    res=Response(status_code=204); res.delete_cookie("kw_session",path="/"); return res
@app.get(P+"/source")
def source(req:Request):
    u=user(req); t=u["tenant_id"]
    with tx(t) as c:
        s=one(c,"SELECT *,verified_at+interval '60 seconds' AS lease_until FROM source WHERE tenant_id=:t",t=t)
        try: fresh(c,t); healthy=True
        except HTTPException: healthy=False
        result={"provider_kind":s["provider_kind"],"state":"healthy" if healthy else ("degraded" if s["state"]=="degraded" else "stale"),"last_verified_at":s["verified_at"],"lease_until":s["lease_until"],"can_ask":healthy}
        if u["role"]=="source_admin":
            j=one(c,"SELECT id,state,stage FROM job WHERE tenant_id=:t AND kind='sync' ORDER BY created_at DESC LIMIT 1",t=t)
            result.update(last_success_at=s["last_success_at"],active_job_id=j["id"] if j and j["state"] in {"queued","running"} else None,error_code=s["error_code"],job=dict(j) if j else None)
        return result
@app.post(P+"/source/sync",status_code=202)
def sync(req:Request,idempotency_key:str|None=Header(None)):
    u=mut(req); admin(u)
    with tx(u["tenant_id"]) as c:
        j=enqueue(c,u["tenant_id"],"sync",u["id"],key(idempotency_key),{"mode":"full"})
        return {"job_id":j["id"],"state":j["state"]}
@app.get(P+"/jobs/{id}")
def job(id:str,req:Request):
    u=user(req)
    with tx(u["tenant_id"]) as c: return job_summary(get_job(c,u,id))
@app.post(P+"/jobs/{id}/cancel",status_code=202)
def cancel(id:str,req:Request):
    u=mut(req); t=u["tenant_id"]
    with tx(t) as c:
        j=get_job(c,u,id)
        if j["kind"]!="ask" or j["state"] not in {"queued","running"}: raise HTTPException(409,"INVALID_TRANSITION")
        result=execute(c,"""UPDATE job SET state='canceled',stage='canceled',fence=fence+1,payload='{}',lease_until=NULL,updated_at=now()
            WHERE tenant_id=:t AND id=:id AND state IN ('queued','running')""",t=t,id=j["id"])
        if result.rowcount!=1: raise HTTPException(409,"INVALID_TRANSITION")
        return {"id":j["id"],"state":"canceled"}
@app.post(P+"/questions",status_code=202)
def questions(body:Question,req:Request,idempotency_key:str|None=Header(None)):
    u=mut(req); t=u["tenant_id"]
    if not body.question.strip(): raise HTTPException(422,"VALIDATION_ERROR")
    with tx(t) as c:
        # enqueue acquires exclusive source lock; avoid shared-to-exclusive lock upgrade.
        execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
        fresh(c,t)
        j=enqueue(c,t,"ask",u["id"],key(idempotency_key),{"question":body.question.strip(),"session":u["session_id"]})
        return {"job_id":j["id"],"state":j["state"]}
@app.get(P+"/documents")
def documents(req:Request,cursor:str|None=None,q:str="",limit:int=25):
    u=user(req); t=u["tenant_id"]
    if len(q)>100 or not 1<=limit<=100: raise HTTPException(422,"VALIDATION_ERROR")
    pos=decode_cursor(u,"documents",cursor,q)
    with tx(t) as c:
        fresh(c,t,True)
        allowed=reader_scope(c,t,u["permission_id"])
        eligibility=ELIGIBLE if allowed is None else ELIGIBLE+" AND d.id=ANY(CAST(:allowed AS uuid[]))"
        extra={} if allowed is None else {"allowed":allowed}
        result=rows(c,"SELECT * FROM ("+eligibility+""") e WHERE (CAST(:pos AS uuid) IS NULL OR document_id>CAST(:pos AS uuid))
          AND position(lower(:q) in lower(title))>0 ORDER BY document_id LIMIT :lim""",t=t,p=u["permission_id"],pos=pos,q=q,lim=limit+1,**extra)
        items=[{"id":x["document_id"],"title":x["title"],"format":x["format"],"version_id":x["version_id"],"indexed_at":x["indexed_at"]} for x in result[:limit]]
        return {"items":items,"next_cursor":encode_cursor(u,"documents",str(items[-1]["id"]),q) if len(result)>limit else None}
def doc(c,u,id):
    fresh(c,u["tenant_id"],True)
    d=one(c,"SELECT * FROM ("+ELIGIBLE+") e WHERE document_id=:id",t=u["tenant_id"],p=u["permission_id"],id=id_or_404(id))
    if not d: raise HTTPException(404,"NOT_FOUND")
    allowed=reader_scope(c,u["tenant_id"],u["permission_id"],[d["document_id"]])
    if allowed is not None and str(d["document_id"]) not in allowed: raise HTTPException(404,"NOT_FOUND")
    return d
@app.get(P+"/documents/{id}")
def document(id:str,req:Request):
    u=user(req); t=u["tenant_id"]
    with tx(t) as c:
        d=doc(c,u,id)
        locations=rows(c,"SELECT id AS location_id,location_label AS label FROM chunk WHERE tenant_id=:t AND version_id=:v ORDER BY ordinal",t=t,v=d["version_id"])
        return {"id":d["document_id"],"title":d["title"],"format":d["format"],"version_id":d["version_id"],"locations":[dict(x) for x in locations],"source_url":P+"/documents/"+str(d["document_id"])+"/original"}
@app.get(P+"/documents/{id}/original")
def original(id:str,req:Request):
    u=user(req); t=u["tenant_id"]
    with tx(t) as c:
        d=doc(c,u,id)
        if settings.provider=="drive":
            from server.drive import Drive
            fid=Drive.safe_id(d["provider_id"])
            url="https://drive.google.com/file/d/"+fid+"/view" if d["format"]=="pdf" else "https://docs.google.com/document/d/"+fid+"/edit"
            return RedirectResponse(url,status_code=303)
        f=one(c,"SELECT body,format FROM sim_file WHERE tenant_id=:t AND file_id=:id AND NOT removed",t=t,id=d["provider_id"])
        if not f: raise HTTPException(404,"NOT_FOUND")
        mime="application/pdf" if f["format"]=="pdf" else "text/plain; charset=utf-8"
        return Response(bytes(f["body"]),media_type=mime,headers={"Content-Security-Policy":"sandbox; default-src 'none'","Content-Disposition":"inline","Cache-Control":"no-store"})
@app.get(P+"/documents/{id}/locations/{location}")
def location(id:str,location:str,req:Request):
    u=user(req); t=u["tenant_id"]
    with tx(t) as c:
        d=doc(c,u,id)
        ch=one(c,"SELECT * FROM chunk WHERE tenant_id=:t AND version_id=:v AND id=:id",t=t,v=d["version_id"],id=id_or_404(location))
        if not ch: raise HTTPException(404,"NOT_FOUND")
        return {"version_id":d["version_id"],"location":{"kind":"page" if ch["location_label"].startswith("Page ") else "section","label":ch["location_label"],"start":ch["start_offset"],"end":ch["end_offset"]},"text":ch["body"]}
@app.get(P+"/answers")
def history(req:Request,cursor:str|None=None,limit:int=25):
    u=user(req); t=u["tenant_id"]
    if not 1<=limit<=100: raise HTTPException(422,"VALIDATION_ERROR")
    pos=decode_cursor(u,"answers",cursor)
    with tx(t) as c:
        result=rows(c,"""SELECT * FROM answer WHERE tenant_id=:t AND user_id=:u AND
          (CAST(:pos AS uuid) IS NULL OR (created_at,id)<(SELECT created_at,id FROM answer WHERE tenant_id=:t AND user_id=:u AND id=CAST(:pos AS uuid)))
          ORDER BY created_at DESC,id DESC LIMIT :lim""",t=t,u=u["id"],pos=pos,lim=limit+1)
        items=[]
        for a in result[:limit]:
            visible=answer_visible(c,t,u,a)
            items.append({"id":a["id"],"state":a["state"] if visible else "unavailable","created_at":a["created_at"],**({"question":a["question"]} if visible else {})})
        return {"items":items,"next_cursor":encode_cursor(u,"answers",str(items[-1]["id"])) if len(result)>limit else None}
@app.get(P+"/answers/{id}")
def answer(id:str,req:Request):
    u=user(req); t=u["tenant_id"]
    with tx(t) as c:
        a=get_answer(c,u,id)
        if not answer_visible(c,t,u,a):
            return {"id":a["id"],"state":"unavailable","created_at":a["created_at"],"reason":"ACCESS_OR_SOURCE_CHANGED"}
        result={"id":a["id"],"state":a["state"],"question":a["question"],"created_at":a["created_at"],"trace_id":a["trace_id"],"valid_until":datetime.now(timezone.utc)+timedelta(seconds=5)}
        if a["state"]=="answered": result["claims"]=citation_items(c,t,a)
        else: result["reason"]=a["reason"]
        return result
@app.get(P+"/answers/{id}/citations/{citation_id}")
def citation(id:str,citation_id:str,req:Request):
    u=user(req); t=u["tenant_id"]
    with tx(t) as c:
        a=get_answer(c,u,id)
        if not answer_visible(c,t,u,a): raise HTTPException(404,"NOT_FOUND")
        result=citation_detail(c,t,a,citation_id)
        result["source_url"]=P+"/documents/"+str(result["document_id"])+"/original"
        if result["location"]["kind"]=="page": result["source_url"]+="#page="+result["location"]["label"].split()[-1]
        return result
@app.delete(P+"/answers/{id}",status_code=204)
def remove(id:str,req:Request):
    u=mut(req); t=u["tenant_id"]
    with tx(t) as c:
        a=get_answer(c,u,id)
        execute(c,"DELETE FROM answer WHERE tenant_id=:t AND id=:id",t=t,id=a["id"])
    return Response(status_code=204)
