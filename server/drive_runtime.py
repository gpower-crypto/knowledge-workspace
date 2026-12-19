"""Production Drive wiring. No real accounts configured in repository or CI.
The original sim_file/sim_change tables serve as local canonical observation cache
for either provider. Only simulator CLI may mutate synthetic source files.
"""
import json
import time
from contextlib import contextmanager
import httpx
from cryptography.fernet import Fernet,InvalidToken
from fastapi import HTTPException
from server.db import tx,one,rows,execute
from server.drive import Drive,DriveError
from server.settings import settings
from server.jobs import current,stage

READONLY_SCOPE="https://www.googleapis.com/auth/drive.readonly"

def encrypt_record(value):
    return Fernet(settings.credential_key.encode()).encrypt(json.dumps(value,separators=(",",":")).encode())
def decrypt_record(value):
    try:
        return json.loads(Fernet(settings.credential_key.encode()).decrypt(bytes(value)))
    except (InvalidToken,ValueError,TypeError):
        raise DriveError("CREDENTIAL_INVALID") from None

def store_credential(c,t,principal,permission_id,refresh):
    if not refresh or not permission_id: raise DriveError("CREDENTIAL_INVALID")
    sealed=encrypt_record({"tenant":str(t),"principal":str(principal),"permission":permission_id,"refresh":refresh})
    execute(c,"""INSERT INTO drive_credential(tenant_id,principal,permission_id,ciphertext)
      VALUES(:t,:p,:permission,:sealed) ON CONFLICT(tenant_id,principal) DO UPDATE
      SET permission_id=excluded.permission_id,ciphertext=excluded.ciphertext,updated_at=now()""",
      t=t,p=str(principal),permission=permission_id,sealed=sealed)

def get_credential(c,t,principal):
    row=one(c,"SELECT permission_id,ciphertext FROM drive_credential WHERE tenant_id=:t AND principal=:p",t=t,p=str(principal))
    if not row: raise DriveError("CREDENTIAL_MISSING")
    payload=decrypt_record(row["ciphertext"])
    if (payload.get("tenant"),payload.get("principal"),payload.get("permission"))!=(str(t),str(principal),row["permission_id"]):
        raise DriveError("CREDENTIAL_BINDING")
    return payload

def exchange(form):
    # Fixed token endpoint, no redirects or caller-supplied host.
    try:
        with httpx.Client(timeout=12,follow_redirects=False,trust_env=False) as client:
            r=client.post("https://oauth2.googleapis.com/token",data={**form,"client_id":settings.oauth_client_id,"client_secret":settings.oauth_client_secret})
            r.raise_for_status(); result=r.json()
    except (httpx.HTTPError,ValueError):
        raise DriveError("TOKEN_EXCHANGE_FAILED") from None
    if not isinstance(result.get("access_token"),str) or not result["access_token"]:
        raise DriveError("TOKEN_EXCHANGE_FAILED")
    scope=result.get("scope")
    if scope is not None and READONLY_SCOPE not in scope.split():
        raise DriveError("INSUFFICIENT_SCOPE")
    return result

def refresh_access(refresh):
    return exchange({"grant_type":"refresh_token","refresh_token":refresh})["access_token"]

@contextmanager
def open_drive(c,t,principal,expected_permission=None):
    cred=get_credential(c,t,principal)
    if expected_permission is not None and cred["permission"]!=expected_permission:
        raise DriveError("CREDENTIAL_BINDING")
    drive=Drive(refresh_access(cred["refresh"]))
    try:
        if drive.permission_id()!=cred["permission"]: raise DriveError("CREDENTIAL_BINDING")
        yield drive
    finally:
        drive.close()

def reader_scope(c,t,p,document_ids=None):
    """Return allowed internal IDs before retrieval / API disclosure.
    None denotes local simulator, empty list denotes no verified Drive documents.
    Any uncertain upstream access result fails closed.
    """
    source=one(c,"SELECT folder_id,provider_kind FROM source WHERE tenant_id=:t",t=t)
    if not source: raise HTTPException(503,"SOURCE_UNAVAILABLE")
    if source["provider_kind"]=="simulator": return None
    if source["provider_kind"]!="drive": raise HTTPException(503,"SOURCE_UNAVAILABLE")
    from server.access import ELIGIBLE
    params={"t":t,"p":p}
    query=ELIGIBLE
    if document_ids is not None:
        if not document_ids: return []
        query+=" AND d.id=ANY(CAST(:ids AS uuid[]))";params["ids"]=[str(x) for x in document_ids]
    # Only metadata here; chunk text cannot be read from SQL until live verification.
    candidates=rows(c,query,**params)
    if not candidates: return []
    user=one(c,"SELECT id,provider_sub FROM member WHERE tenant_id=:t AND permission_id=:p AND active",t=t,p=p)
    if not user or not user["provider_sub"]: raise HTTPException(503,"SOURCE_UNAVAILABLE")
    try:
        started=time.monotonic()
        allowed=[]
        with open_drive(c,t,user["id"],p) as drive:
            for doc in candidates:
                if time.monotonic()-started>15: raise DriveError("VERIFY_DEADLINE")
                status=drive.verify_reader(source["folder_id"],doc["provider_id"],doc["provider_version"])
                if status=="allowed_current": allowed.append(str(doc["document_id"]))
                elif status not in {"denied","changed"}: raise DriveError("PROVIDER_UNAVAILABLE")
        return allowed
    except DriveError:
        raise HTTPException(503,"SOURCE_UNAVAILABLE") from None

def apply_observation(c,t,item):
    file_id=Drive.safe_id(item["file_id"])
    previous=one(c,"SELECT * FROM sim_file WHERE tenant_id=:t AND file_id=:id",t=t,id=file_id)
    removed=bool(item.get("removed"))
    quarantined=bool(item.get("quarantined"))
    if removed and not previous: return False
    if removed or quarantined:
        version=int(previous["version"]) if previous else 0
        title="Unavailable document";fmt=previous["format"] if previous else "google_doc"
        body=b"";acl=[]
    else:
        version=int(item["version"])
        title=item["title"];fmt=item["format"];body=bytes(item["body"]);acl=sorted(set(item["acl"]))
        if version<0 or fmt not in {"pdf","google_doc"} or len(body)>10*1024*1024:
            raise DriveError("INVALID_RESPONSE")
    if previous and (previous["version"],previous["title"],previous["format"],bytes(previous["body"]),sorted(previous["acl"]),previous["removed"],previous["unsupported_acl"])==(version,title,fmt,body,acl,removed,quarantined):
        return False
    execute(c,"""INSERT INTO sim_file(tenant_id,file_id,title,format,version,body,acl,removed,unsupported_acl)
      VALUES(:t,:id,:title,:fmt,:v,:body,:acl,:removed,:q)
      ON CONFLICT(tenant_id,file_id) DO UPDATE SET title=excluded.title,format=excluded.format,
      version=excluded.version,body=excluded.body,acl=excluded.acl,removed=excluded.removed,unsupported_acl=excluded.unsupported_acl""",
      t=t,id=file_id,title=title,fmt=fmt,v=version,body=body,acl=acl,removed=removed,q=quarantined)
    execute(c,"INSERT INTO sim_change(tenant_id,file_id,removed) VALUES(:t,:id,:removed)",t=t,id=file_id,removed=removed)
    return True

def refresh_snapshot(j):
    """Fetch complete remote snapshot outside write transaction, then fence publish.
    Cache and opaque provider cursor commit together; existing indexing cursor
    replays durable cache changes if the worker crashes before indexing.
    """
    t=j["tenant_id"]
    if not stage(j,"reconciling"): return False
    with tx(t) as c:
        source=one(c,"""SELECT *,last_full_at IS NULL OR last_full_at<now()-interval '1 hour' AS full_due
          FROM source WHERE tenant_id=:t AND provider_kind='drive'""",t=t)
        if not source: raise DriveError("SOURCE_UNAVAILABLE")
        source=dict(source)
        cred=get_credential(c,t,"indexer")
        if one(c,"SELECT id FROM member WHERE tenant_id=:t AND permission_id=:p",t=t,p=cred["permission"]):
            raise DriveError("INDEXER_READER_COLLISION")
    drive=Drive(refresh_access(cred["refresh"]))
    try:
        if drive.permission_id()!=cred["permission"]: raise DriveError("CREDENTIAL_BINDING")
        full=bool(source["full_due"] or not source["remote_cursor"] or j["payload"].get("mode")=="full")
        if full: observations,cursor=drive.full_snapshot(source["folder_id"])
        else:
            try:
                result=drive.incremental_snapshot(source["folder_id"],source["remote_cursor"])
                full=result["full"];observations,cursor=result["snapshot"]
            except DriveError as exc:
                if str(exc)!="INVALID_CURSOR": raise
                full=True;observations,cursor=drive.full_snapshot(source["folder_id"])
    finally: drive.close()
    if not isinstance(cursor,str) or not cursor or len(observations)>500: raise DriveError("INVALID_RESPONSE")
    with tx(t) as c:
        live=one(c,"SELECT * FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
        if not current(c,j,True): return False
        if live["epoch"]!=source["epoch"] or live["folder_id"]!=source["folder_id"] or live["remote_cursor"]!=source["remote_cursor"]:
            raise DriveError("SOURCE_CHANGED_DURING_READ")
        changes=False
        if full:
            seen={x["file_id"] for x in observations}
            for existing in rows(c,"SELECT file_id FROM sim_file WHERE tenant_id=:t AND NOT removed",t=t):
                if existing["file_id"] not in seen:
                    changes=apply_observation(c,t,{"file_id":existing["file_id"],"removed":True}) or changes
        for item in observations:
            changes=apply_observation(c,t,item) or changes
        n=one(c,"SELECT count(*) AS n FROM sim_file WHERE tenant_id=:t AND NOT removed",t=t)["n"]
        if n>100: raise DriveError("SOURCE_LIMIT")
        execute(c,"""UPDATE source SET remote_cursor=:cursor,epoch=epoch+:bump,
          state=CASE WHEN :changed THEN 'stale' ELSE state END,
          verified_at=CASE WHEN :changed THEN NULL ELSE verified_at END
          WHERE tenant_id=:t""",t=t,cursor=cursor,bump=int(changes),changed=changes)
    return True
