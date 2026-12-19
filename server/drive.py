"""Bounded, read-only Drive v3 protocol. Local runtime does not enable external
accounts. Explicit indexer and reader tokens must remain separate.
"""
import json
import re
import httpx

class DriveError(RuntimeError): pass

class Drive:
    def __init__(self,token,transport=None):
        self.client=httpx.Client(base_url="https://www.googleapis.com/drive/v3",headers={"Authorization":"Bearer "+token},timeout=15,follow_redirects=False,trust_env=False,transport=transport)
    def close(self): self.client.close()
    def get(self,path,params=None,raw=False):
        try:
            with self.client.stream("GET",path,params=params) as response:
                if response.status_code==404: raise DriveError("NOT_FOUND")
                if response.status_code==410: raise DriveError("INVALID_CURSOR")
                response.raise_for_status()
                limit=10*1024*1024 if raw else 1024*1024
                data=bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data)>limit: raise DriveError("CONTENT_SIZE")
        except httpx.HTTPError:
            raise DriveError("PROVIDER_UNAVAILABLE") from None
        if raw: return bytes(data)
        try: return json.loads(data)
        except (ValueError,UnicodeError): raise DriveError("INVALID_RESPONSE") from None
    @staticmethod
    def safe_id(value):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}",value): raise DriveError("INVALID_ID")
        return value
    def metadata(self,file_id):
        return self.get("/files/"+self.safe_id(file_id),{"fields":"id,name,mimeType,version,parents,trashed,size,driveId,shortcutDetails,capabilities(canDownload)"})
    def start_cursor(self):
        return self.get("/changes/startPageToken")["startPageToken"]
    def folder_page(self,folder_id,page_token=None):
        p={"q":f"'{self.safe_id(folder_id)}' in parents and trashed = false","fields":"nextPageToken,files(id,name,mimeType,version,parents,trashed,size,driveId)","pageSize":100}
        if page_token: p["pageToken"]=page_token
        return self.get("/files",p)
    def changes_page(self,page_token):
        return self.get("/changes",{"pageToken":page_token,"fields":"nextPageToken,newStartPageToken,changes(fileId,removed,file(id,version,trashed,parents))","includeRemoved":"true"})
    def permission_page(self,file_id,page_token=None):
        p={"fields":"nextPageToken,permissions(id,type,role,deleted,expirationTime,permissionDetails)","pageSize":100}
        if page_token: p["pageToken"]=page_token
        return self.get("/files/"+self.safe_id(file_id)+"/permissions",p)
    def permission_id(self):
        return self.get("/about",{"fields":"user(permissionId)"})["user"]["permissionId"]
    def content(self,file_id,mime):
        path="/files/"+self.safe_id(file_id)
        if mime=="application/pdf": return self.get(path,{"alt":"media"},raw=True)
        if mime=="application/vnd.google-apps.document": return self.get(path+"/export",{"mimeType":"text/plain"},raw=True)
        raise DriveError("UNSUPPORTED_FORMAT")
    def verify_reader(self,folder_id,file_id,version):
        try:
            first=self.metadata(file_id)
            if first.get("trashed") or folder_id not in first.get("parents",[]) or first.get("driveId") or str(first.get("version"))!=str(version):
                return "changed"
            if not first.get("capabilities",{}).get("canDownload"): return "denied"
            self.content(file_id,first["mimeType"])
            last=self.metadata(file_id)
            return "allowed_current" if first==last else "changed"
        except DriveError as exc:
            return "denied" if str(exc)=="NOT_FOUND" else "unavailable"
    @staticmethod
    def paged(fetch,key,max_items=100):
        items=[]; token=None; seen=set()
        for _ in range(20):
            page=fetch(token)
            values=page.get(key)
            if not isinstance(values,list): raise DriveError("INVALID_RESPONSE")
            items.extend(values)
            if len(items)>max_items: raise DriveError("SOURCE_LIMIT")
            token=page.get("nextPageToken")
            if not token: return items
            if token in seen: raise DriveError("CURSOR_LOOP")
            seen.add(token)
        raise DriveError("PAGE_LIMIT")
    def permissions(self,file_id):
        return self.paged(lambda token:self.permission_page(file_id,token),"permissions",max_items=500)
    @staticmethod
    def direct_acl(permissions,parent_permissions):
        # My Drive may not distinguish inherited grants. Exclude ambiguous
        # grants rather than incorrectly treating them as direct access.
        parent_ids=set()
        for p in parent_permissions:
            if p.get("deleted"): continue
            if p.get("type")!="user" or not p.get("id"): raise DriveError("UNSUPPORTED_PARENT_ACL")
            parent_ids.add(p["id"])
        grants=set()
        for p in permissions:
            if p.get("deleted"): continue
            if p.get("type")!="user" or not p.get("id") or p.get("role") not in {"owner","writer","commenter","reader"}:
                raise DriveError("UNSUPPORTED_ACL")
            if p.get("role")!="owner" and p["id"] in parent_ids: raise DriveError("AMBIGUOUS_ACL")
            if any(x.get("inherited") or x.get("inheritedFrom") for x in p.get("permissionDetails",[])):
                raise DriveError("AMBIGUOUS_ACL")
            if p.get("expirationTime"): continue
            grants.add(p["id"])
        return sorted(grants)
    def observe(self,folder_id,file_id,parent_permissions):
        try: first=self.metadata(file_id)
        except DriveError as exc:
            if str(exc)=="NOT_FOUND": return {"file_id":file_id,"removed":True}
            raise
        if first.get("trashed") or folder_id not in first.get("parents",[]):
            return {"file_id":file_id,"removed":True}
        mime=first.get("mimeType")
        if first.get("driveId") or first.get("shortcutDetails") or mime not in {"application/pdf","application/vnd.google-apps.document"}:
            return {"file_id":file_id,"quarantined":True,"reason":"UNSUPPORTED_FORMAT"}
        if not first.get("version") or not first.get("name"): raise DriveError("INVALID_RESPONSE")
        try: acl=self.direct_acl(self.permissions(file_id),parent_permissions)
        except DriveError as exc:
            if str(exc) in {"UNSUPPORTED_ACL","UNSUPPORTED_PARENT_ACL","AMBIGUOUS_ACL"}:
                return {"file_id":file_id,"quarantined":True,"reason":str(exc)}
            raise
        body=self.content(file_id,mime)
        last=self.metadata(file_id)
        if first!=last: raise DriveError("SOURCE_CHANGED_DURING_READ")
        return {"file_id":file_id,"version":str(first["version"]),"title":first["name"],"format":"pdf" if mime=="application/pdf" else "google_doc","acl":acl,"body":body}
    def changes(self,cursor):
        ids=set(); token=cursor; seen=set()
        for _ in range(20):
            if token in seen: raise DriveError("CURSOR_LOOP")
            seen.add(token); page=self.changes_page(token)
            if not isinstance(page.get("changes"),list): raise DriveError("INVALID_RESPONSE")
            for change in page["changes"]:
                if change.get("fileId"): ids.add(change["fileId"])
            if len(ids)>500: raise DriveError("CHANGE_LIMIT")
            if page.get("nextPageToken"):
                token=page["nextPageToken"]; continue
            if not page.get("newStartPageToken"): raise DriveError("INVALID_RESPONSE")
            return sorted(ids),page["newStartPageToken"]
        raise DriveError("PAGE_LIMIT")
    def full_snapshot(self,folder_id):
        """Return complete observations + cursor; caller must commit atomically."""
        token=self.start_cursor()
        folder=self.metadata(folder_id)
        if folder.get("driveId") or folder.get("trashed") or folder.get("mimeType")!="application/vnd.google-apps.folder":
            raise DriveError("UNSUPPORTED_FOLDER")
        parents=self.permissions(folder_id)
        files=self.paged(lambda p:self.folder_page(folder_id,p),"files")
        observed={x["id"]:self.observe(folder_id,x["id"],parents) for x in files}
        changed,cursor=self.changes(token)
        if folder_id in changed: raise DriveError("FOLDER_CHANGED_DURING_SCAN")
        for id in changed:
            result=self.observe(folder_id,id,parents)
            if id in observed or not result.get("removed"): observed[id]=result
        if sum(not x.get("removed") for x in observed.values())>100: raise DriveError("SOURCE_LIMIT")
        return list(observed.values()),cursor
    def incremental_snapshot(self,folder_id,cursor):
        ids,next_cursor=self.changes(cursor)
        if folder_id in ids: return {"full":True,"snapshot":self.full_snapshot(folder_id)}
        parent=self.permissions(folder_id)
        return {"full":False,"snapshot":([self.observe(folder_id,id,parent) for id in ids],next_cursor)}
