"""Durable leased job orchestration; fence every publish."""
import hashlib
import json
import uuid
from fastapi import HTTPException
from server.db import tx,one,rows,execute
from server.settings import settings

def enqueue(c,t,kind,user,key,payload):
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # Serialize queue decisions per tenant; all callers use this boundary.
    execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
    previous=one(c,"SELECT * FROM job WHERE tenant_id=:t AND user_id IS NOT DISTINCT FROM CAST(:u AS uuid) AND idem_key=:k",t=t,u=user,k=key)
    if previous:
        if previous["payload_hash"]!=digest: raise HTTPException(409,"IDEMPOTENCY_MISMATCH")
        return previous
    active=one(c,"""SELECT * FROM job WHERE tenant_id=:t AND kind=:kind AND state IN ('queued','running')
        AND (:kind='sync' OR user_id=CAST(:u AS uuid))""",t=t,kind=kind,u=user)
    if active:
        if kind=="sync": return active
        raise HTTPException(409,"QUESTION_IN_PROGRESS")
    if kind=="ask":
        n=one(c,"SELECT count(*) AS n FROM job WHERE tenant_id=:t AND user_id=:u AND kind='ask' AND created_at>now()-interval '1 minute'",t=t,u=user)["n"]
        if n>=5: raise HTTPException(429,"RATE_LIMIT")
    return one(c,"""INSERT INTO job(tenant_id,id,user_id,kind,state,stage,payload,idem_key,payload_hash)
        VALUES(:t,:id,:u,:kind,'queued','queued',CAST(:payload AS jsonb),:key,:digest) RETURNING *""",
        t=t,id=str(uuid.uuid4()),u=user,kind=kind,payload=json.dumps(payload),key=key,digest=digest)

def claim(kind=None):
    with tx() as c:
        # A stale worker cannot publish after another worker reclaims its lease.
        return one(c,"""WITH candidate AS (
           SELECT tenant_id,id FROM job WHERE ((state='queued' AND available_at<=now()) OR
            (state='running' AND lease_until<now())) AND attempt<5 AND (CAST(:kind AS text) IS NULL OR kind=CAST(:kind AS text))
           ORDER BY CASE WHEN kind='sync' THEN 0 ELSE 1 END,created_at
           FOR UPDATE SKIP LOCKED LIMIT 1)
           UPDATE job j SET state='running',stage='starting',attempt=attempt+1,fence=fence+1,
           lease_until=now()+interval '180 seconds',updated_at=now()
           FROM candidate x WHERE (j.tenant_id,j.id)=(x.tenant_id,x.id) RETURNING j.*""",kind=kind)

def current(c,j,lock=False):
    return one(c,"""SELECT * FROM job WHERE tenant_id=:t AND id=:id AND fence=:f AND state='running'
      AND lease_until>now()"""+(" FOR UPDATE" if lock else ""),t=j["tenant_id"],id=j["id"],f=j["fence"])

def stage(j,name):
    with tx(j["tenant_id"]) as c:
        if not current(c,j,True): return False
        execute(c,"UPDATE job SET stage=:stage,lease_until=now()+interval '180 seconds',updated_at=now() WHERE tenant_id=:t AND id=:id",t=j["tenant_id"],id=j["id"],stage=name)
        return True

def finish(c,j,state,error=None):
    if not current(c,j,True): return False
    execute(c,"UPDATE job SET state=:state,stage=:state,error_code=:err,lease_until=NULL,updated_at=now() WHERE tenant_id=:t AND id=:id",
      t=j["tenant_id"],id=j["id"],state=state,err=error)
    return True

def schedule():
    with tx() as c:
        # Bounded exhausted jobs must not remain active forever.
        execute(c,"UPDATE job SET state='failed',stage='failed',error_code='LEASE_EXHAUSTED',payload='{}',updated_at=now() WHERE state='running' AND lease_until<now() AND attempt>=5")
        pending=rows(c,"""SELECT s.tenant_id FROM source s WHERE s.provider_kind=:provider AND
          (s.verified_at IS NULL OR s.verified_at<now()-interval '30 seconds')
          AND NOT EXISTS(SELECT 1 FROM job j WHERE j.tenant_id=s.tenant_id AND j.kind='sync'
            AND (j.state IN ('queued','running') OR j.updated_at>now()-interval '15 seconds'))""",provider=settings.provider)
    for item in pending:
        t=item["tenant_id"]
        with tx(t) as c:
            enqueue(c,t,"sync",None,str(uuid.uuid4()),{"mode":"incremental"})
