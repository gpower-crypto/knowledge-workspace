"""External Google Drive API adapter; not enabled or called in local profile.
No account setup, credentials, refresh-token storage or OAuth callback is authorized here.
Callers must supply separately enrolled reader and indexer OAuth access tokens.
"""
import httpx
class DriveError(RuntimeError): pass

class Drive:
    def __init__(self,token):
        self.client=httpx.Client(base_url="https://www.googleapis.com/drive/v3",headers={"Authorization":"Bearer "+token},timeout=15,follow_redirects=False,trust_env=False)
    def get(self,path,params=None,raw=False):
        try:
            response=self.client.get(path,params=params)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise DriveError("PROVIDER_UNAVAILABLE") from None
        if raw:
            if len(response.content)>10*1024*1024: raise DriveError("CONTENT_SIZE")
            return response.content
        return response.json()
    def metadata(self,file_id):
        return self.get("/files/"+self.safe_id(file_id),{"fields":"id,name,mimeType,version,parents,trashed,size,driveId,shortcutDetails,capabilities(canDownload)"})
    @staticmethod
    def safe_id(value):
        import re
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}",value): raise DriveError("INVALID_ID")
        return value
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
        # Invoke on reader-scoped client, never indexer client. Any error fails closed.
        try:
            first=self.metadata(file_id)
            if first.get("trashed") or folder_id not in first.get("parents",[]) or first.get("driveId") or str(first.get("version"))!=str(version):
                return "changed"
            if not first.get("capabilities",{}).get("canDownload"): return "denied"
            self.content(file_id,first["mimeType"])
            last=self.metadata(file_id)
            return "allowed_current" if first==last else "changed"
        except DriveError: return "unavailable"
