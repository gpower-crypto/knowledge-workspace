import hashlib
import secrets
from datetime import datetime,timezone
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError,VerificationError
from fastapi import HTTPException
from server.db import tx,one,execute
from server.settings import settings

def hash_token(token): return hashlib.sha256(token.encode()).hexdigest()
def login(username,password):
    with tx() as c:
        u=one(c,"SELECT * FROM member WHERE username=:u AND active",u=username)
        try:
            valid=u is not None and PasswordHasher().verify(u["password_hash"],password)
        except (VerifyMismatchError,VerificationError): valid=False
        if not valid: raise HTTPException(401,"INVALID_CREDENTIALS")
        return create_session(c,u,"local")

def create_session(c,u,mode):
    token=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(32)
    execute(c,"INSERT INTO session(id,tenant_id,user_id,csrf,expires_at,auth_mode) VALUES(:id,:t,:u,:csrf,now()+interval '8 hours',:mode)",id=hash_token(token),t=u["tenant_id"],u=u["id"],csrf=csrf,mode=mode)
    return token,csrf

def actor(token):
    if not token: raise HTTPException(401,"SESSION_REQUIRED")
    with tx() as c:
        u=one(c,"""SELECT m.*,s.csrf,s.id AS session_id,t.name AS tenant_name
        FROM session s JOIN member m ON (m.tenant_id,m.id)=(s.tenant_id,s.user_id)
        JOIN tenant t ON t.id=m.tenant_id WHERE s.id=:id AND s.expires_at>now() AND m.active AND s.auth_mode=:mode""",id=hash_token(token),mode='google' if settings.profile=='production' else 'local')
        if not u: raise HTTPException(401,"SESSION_REQUIRED")
        return dict(u)

def require_csrf(u,token):
    if not token or not secrets.compare_digest(u["csrf"],token): raise HTTPException(403,"CSRF_REQUIRED")

def fresh(c,t,lock=False):
    sql="""SELECT *,verified_at+interval '60 seconds' AS lease_until FROM source
      WHERE tenant_id=:t AND provider_kind=:kind AND state='healthy' AND verified_at>now()-interval '60 seconds'
      AND NOT EXISTS (SELECT 1 FROM sim_fault WHERE tenant_id=:t)"""
    row=one(c,sql+(" FOR SHARE" if lock else ""),t=t,kind=settings.provider)
    if not row: raise HTTPException(503,"SOURCE_UNAVAILABLE")
    return row

# Simulator is authoritative for local source state. Both mirror and source must agree.
# All read paths use this exact relation. Never return an indexer-only file.
ELIGIBLE="""SELECT d.id AS document_id,d.title,d.format,d.provider_id,d.current_version_id AS version_id,d.acl_generation,v.indexed_at,d.provider_version
 FROM document d JOIN document_version v ON (v.tenant_id,v.id)=(d.tenant_id,d.current_version_id)
 JOIN sim_file f ON (f.tenant_id,f.file_id)=(d.tenant_id,d.provider_id)
 WHERE d.tenant_id=:t AND d.state='ready' AND :p=ANY(d.acl)
 AND :p=ANY(f.acl) AND NOT f.removed AND NOT f.unsupported_acl
 AND d.provider_version=f.version"""
def current_member(c,t,user):
    return one(c,"SELECT * FROM member WHERE tenant_id=:t AND id=:u AND active",t=t,u=user)
