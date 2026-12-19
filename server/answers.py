"""Model execution and disclosure gate. No partial streaming."""
import json
import time
import uuid
from fastapi import HTTPException
from pydantic import ValidationError
from server.access import fresh,current_member,ELIGIBLE
from server.db import tx,one,rows,execute
from server.jobs import current,stage,finish
from server.retrieval import rank,bounded_context
from server.model import validate_output
from server.settings import settings
from server.drive_runtime import reader_scope

def active_session(c,t,u,session_id):
    return one(c,"SELECT id FROM session WHERE tenant_id=:t AND user_id=:u AND id=:s AND expires_at>now() AND auth_mode=:mode",t=t,u=u,s=session_id,mode="google" if settings.profile=="production" else "local")

def context_current(c,t,p,context):
    ids=[str(ch["document_id"]) for ch in context]
    allowed=reader_scope(c,t,p,ids)
    if allowed is not None and not set(ids).issubset(set(allowed)): return False
    eligible={str(x["document_id"]):x for x in rows(c,ELIGIBLE,t=t,p=p)}
    for ch in context:
        d=eligible.get(str(ch["document_id"]))
        if not d or str(d["version_id"])!=str(ch["version_id"]) or d["acl_generation"]!=ch["acl_generation"]: return False
    return True

def persist(c,j,state,reason,claims,context,trace):
    if not current(c,j,True): return False
    t=j["tenant_id"]; tid=str(uuid.uuid4())
    question=j["payload"]["question"] if state!="unavailable" else ""
    execute(c,"""INSERT INTO answer(tenant_id,id,user_id,question,state,claims,reason,trace_id)
      VALUES(:t,:id,:u,:q,:state,CAST(:claims AS jsonb),:reason,:trace)""",t=t,id=j["id"],u=j["user_id"],q=question,state=state,claims=json.dumps(claims),reason=reason,trace=tid)
    for ch in context:
        execute(c,"""INSERT INTO answer_dependency(tenant_id,answer_id,chunk_id,document_id,version_id,acl_generation)
          VALUES(:t,:a,:ch,:d,:v,:g)""",t=t,a=j["id"],ch=ch["id"],d=ch["document_id"],v=ch["version_id"],g=ch["acl_generation"])
    execute(c,"INSERT INTO trace(tenant_id,id,data) VALUES(:t,:id,CAST(:data AS jsonb))",t=t,id=tid,data=json.dumps(trace))
    # Clear queued question from job payload once terminal; answer retention owns text.
    execute(c,"UPDATE job SET payload='{}' WHERE tenant_id=:t AND id=:id",t=t,id=j["id"])
    finish(c,j,"succeeded")
    return True

def run_question(j,embedding,generator,barrier=lambda phase:None):
    t=j["tenant_id"]; u=j["user_id"]; q=j["payload"]["question"]
    timing=time.monotonic(); context=[]; epoch=None
    trace={"retriever":"fts-cosine-rrf-v1","embedding_revision":settings.embed_revision,"method":"hybrid","k":5,"billed_api_cost_usd":0,"cost_basis":"local_no_paid_api","input_tokens":None,"output_tokens":None}
    def unavailable():
        with tx(t) as c:
            execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR SHARE",t=t)
            persist(c,j,"unavailable","ACCESS_OR_SOURCE_CHANGED",[],[],trace)
    try:
        if not stage(j,"checking_access"): return
        with tx(t) as c:
            fresh(c,t,True)
            member=current_member(c,t,u)
            if not member or not active_session(c,t,u,j["payload"]["session"]): raise HTTPException(401,"SESSION_REQUIRED")
        if not stage(j,"retrieving"): return
        start=time.monotonic(); emb=embedding.embed([q])[0]
        with tx(t) as c:
            s=fresh(c,t,True); epoch=s["epoch"]
            member=current_member(c,t,u)
            if not member: raise HTTPException(401,"SESSION_REQUIRED")
            context=bounded_context(rank(c,t,member["permission_id"],q,emb))
        trace["retrieval_ms"]=round((time.monotonic()-start)*1000)
        barrier("before_context")
        if not stage(j,"generating"): return
        with tx(t) as c:
            s=fresh(c,t,True); member=current_member(c,t,u)
            if s["epoch"]!=epoch or not member or not active_session(c,t,u,j["payload"]["session"]) or not context_current(c,t,member["permission_id"],context):
                raise HTTPException(503,"ACCESS_OR_SOURCE_CHANGED")
            # Linearization point for context assembly; no transaction spans model inference.
        if not context:
            state="abstained"; reason="INSUFFICIENT_EVIDENCE"; claims=[]
        else:
            try:
                result,model_trace=generator.generate(q,context)
                trace.update(model_trace)
                claims=validate_output(result,context)
                if claims is None:
                    state="abstained"; reason="OUTPUT_UNVERIFIED"; claims=[]
                elif not claims:
                    state="abstained"; reason="INSUFFICIENT_EVIDENCE"
                else:
                    state="answered"; reason=None
            except ValidationError:
                state="abstained"; reason="OUTPUT_UNVERIFIED"; claims=[]
        barrier("before_release")
        if not stage(j,"validating"): return
        with tx(t) as c:
            s=fresh(c,t,True); member=current_member(c,t,u)
            if s["epoch"]!=epoch or not member or not active_session(c,t,u,j["payload"]["session"]) or not context_current(c,t,member["permission_id"],context):
                raise HTTPException(503,"ACCESS_OR_SOURCE_CHANGED")
            trace["wall_ms"]=round((time.monotonic()-timing)*1000)
            persist(c,j,state,reason,claims,context,trace)
    except HTTPException:
        unavailable()

def answer_visible(c,t,u,a):
    if a["state"]=="unavailable": return False
    try: fresh(c,t,True)
    except HTTPException: return False
    deps=rows(c,"SELECT document_id,version_id,acl_generation FROM answer_dependency WHERE tenant_id=:t AND answer_id=:id",t=t,id=a["id"])
    try: return context_current(c,t,u["permission_id"],deps)
    except HTTPException: return False

def citation_items(c,t,a):
    output=[]; n=0
    for claim in a["claims"]:
        citations=[]
        for cite in claim["citations"]:
            n+=1
            row=one(c,"""SELECT d.title,d.id AS document_id,ch.location_label,ch.body,ch.start_offset,ch.end_offset,ch.version_id
              FROM answer_dependency dep JOIN chunk ch ON (ch.tenant_id,ch.id)=(dep.tenant_id,dep.chunk_id)
              JOIN document d ON (d.tenant_id,d.id)=(dep.tenant_id,dep.document_id)
              WHERE dep.tenant_id=:t AND dep.answer_id=:a AND dep.chunk_id=:ch""",t=t,a=a["id"],ch=cite["chunk_id"])
            if not row or cite["quote"] not in row["body"]: raise HTTPException(404,"NOT_FOUND")
            citations.append({"id":str(n),"number":n,"document_title":row["title"],"location_label":row["location_label"]})
        output.append({"text":claim["text"],"citations":citations})
    return output

def citation_detail(c,t,a,citation_id):
    n=0
    for claim in a["claims"]:
        for cite in claim["citations"]:
            n+=1
            if str(n)!=citation_id: continue
            row=one(c,"""SELECT d.id AS document_id,ch.location_label,ch.body,ch.start_offset,ch.end_offset,ch.version_id
              FROM answer_dependency dep JOIN chunk ch ON (ch.tenant_id,ch.id)=(dep.tenant_id,dep.chunk_id)
              JOIN document d ON (d.tenant_id,d.id)=(dep.tenant_id,dep.document_id)
              WHERE dep.tenant_id=:t AND dep.answer_id=:a AND dep.chunk_id=:ch""",t=t,a=a["id"],ch=cite["chunk_id"])
            if not row: break
            i=row["body"].find(cite["quote"])
            if i<0: break
            return {"id":str(n),"number":n,"document_id":row["document_id"],"version_id":row["version_id"],
              "location":{"kind":"page" if row["location_label"].startswith("Page ") else "section","label":row["location_label"],"start":row["start_offset"],"end":row["end_offset"]},
              "quote":cite["quote"],"surrounding_text":row["body"],"highlight":{"start":i,"end":i+len(cite["quote"])}}
    raise HTTPException(404,"NOT_FOUND")
