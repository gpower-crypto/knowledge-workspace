"""Google OIDC login for pre-enrolled memberships only; no local fallback.
No account or OAuth client is created by this code. Production starts only with
explicit HTTPS origin, client credentials and Fernet key supplied by operator.
"""
import base64
import hashlib
import secrets
import hmac
from urllib.parse import urlencode
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import RedirectResponse
from server.db import tx,one,execute
from server.settings import settings
from server.access import create_session,hash_token
from server.drive import Drive,DriveError
from server.drive_runtime import READONLY_SCOPE,encrypt_record,decrypt_record,exchange,store_credential

router=APIRouter()
def enabled():
    if settings.profile!="production" or settings.provider!="drive":
        raise HTTPException(404,"NOT_FOUND")
def callback_url(): return settings.origin+"/api/v1/oauth/callback"
def challenge(verifier): return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
@router.get("/auth/config")
def config(): return {"mode":"google" if settings.profile=="production" else "local"}

@router.get("/oauth/start")
def start():
    enabled()
    state=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(64);nonce=secrets.token_urlsafe(32)
    with tx() as c:
        execute(c,"DELETE FROM oauth_flow WHERE expires_at<now()")
        execute(c,"INSERT INTO oauth_flow(state_hash,encrypted_flow,expires_at) VALUES(:h,:v,now()+interval '5 minutes')",
            h=hash_token(state),v=encrypt_record({"verifier":verifier,"nonce":nonce}))
    url="https://accounts.google.com/o/oauth2/v2/auth?"+urlencode({
      "client_id":settings.oauth_client_id,"redirect_uri":callback_url(),"response_type":"code",
      "scope":"openid "+READONLY_SCOPE,"state":state,"nonce":nonce,"code_challenge":challenge(verifier),
      "code_challenge_method":"S256","access_type":"offline","prompt":"consent"})
    response=RedirectResponse(url,status_code=303)
    response.set_cookie("kw_oauth_state",state,secure=True,httponly=True,samesite="lax",max_age=300,path="/api/v1/oauth/callback")
    return response

def verify_id_token(token,nonce):
    from google.oauth2 import id_token
    from google.auth.transport.requests import Request as GoogleRequest
    info=id_token.verify_oauth2_token(token,GoogleRequest(),settings.oauth_client_id)
    if not hmac.compare_digest(str(info.get("nonce","")),nonce) or not info.get("sub"):
        raise DriveError("IDENTITY_INVALID")
    return str(info["sub"])

@router.get("/oauth/callback")
def callback(req:Request,code:str="",state:str=""):
    enabled()
    cookie=req.cookies.get("kw_oauth_state","")
    if not code or not state or not hmac.compare_digest(cookie,state) or len(state)>200 or len(code)>4096:
        raise HTTPException(401,"IDENTITY_INVALID")
    with tx() as c:
        row=one(c,"DELETE FROM oauth_flow WHERE state_hash=:h AND expires_at>now() RETURNING encrypted_flow",h=hash_token(state))
    if not row: raise HTTPException(401,"IDENTITY_INVALID")
    try:
        flow=decrypt_record(row["encrypted_flow"])
        token=exchange({"grant_type":"authorization_code","code":code,"redirect_uri":callback_url(),"code_verifier":flow["verifier"]})
        if not token.get("id_token") or not token.get("refresh_token"): raise DriveError("IDENTITY_INVALID")
        sub=verify_id_token(token["id_token"],flow["nonce"])
        drive=Drive(token["access_token"])
        try: permission=drive.permission_id()
        finally: drive.close()
        with tx() as c:
            u=one(c,"""SELECT m.* FROM member m JOIN source s ON s.tenant_id=m.tenant_id
              WHERE m.provider_sub=:sub AND m.permission_id=:p AND m.active AND s.provider_kind='drive'""",sub=sub,p=permission)
            if not u: raise DriveError("IDENTITY_INVALID")
            if one(c,"SELECT principal FROM drive_credential WHERE tenant_id=:t AND principal='indexer' AND permission_id=:p",t=u["tenant_id"],p=permission):
                raise DriveError("IDENTITY_INVALID")
            store_credential(c,u["tenant_id"],u["id"],permission,token["refresh_token"])
            session,_=create_session(c,u,"google")
    except Exception:
        # Never reflect provider/token/identity details to browser or logs.
        raise HTTPException(401,"IDENTITY_INVALID") from None
    response=RedirectResponse("/",status_code=303)
    response.delete_cookie("kw_oauth_state",path="/api/v1/oauth/callback",secure=True,httponly=True,samesite="lax")
    response.set_cookie("kw_session",session,secure=True,httponly=True,samesite="lax",max_age=28800,path="/")
    return response
