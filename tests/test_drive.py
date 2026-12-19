import httpx
import pytest
from server.drive import Drive,DriveError

def test_reader_token_and_bounded_content():
    seen=[]
    def handler(request):
        seen.append((request.url.host,request.headers["Authorization"],request.url.path))
        if request.url.params.get("alt")=="media": return httpx.Response(200,content=b"synthetic")
        return httpx.Response(200,json={"id":"file","name":"Test","mimeType":"application/pdf","version":"7","parents":["folder"],"capabilities":{"canDownload":True}})
    drive=Drive("reader-fixture-token",httpx.MockTransport(handler))
    assert drive.verify_reader("folder","file","7")=="allowed_current"
    assert all(host=="www.googleapis.com" and auth=="Bearer reader-fixture-token" for host,auth,_ in seen)
    assert len(seen)==3
    drive.close()

def test_permission_and_pagination_fail_closed():
    user={"id":"reader","type":"user","role":"reader"}
    assert Drive.direct_acl([user],[])==["reader"]
    with pytest.raises(DriveError,match="AMBIGUOUS_ACL"): Drive.direct_acl([user],[user])
    with pytest.raises(DriveError,match="UNSUPPORTED_ACL"): Drive.direct_acl([{"id":"domain","type":"domain","role":"reader"}],[])
    with pytest.raises(DriveError,match="CURSOR_LOOP"): Drive.paged(lambda t:{"files":[],"nextPageToken":"same"},"files")

def test_cursor_expiry_and_removed_reader():
    drive=Drive("reader-fixture-token",httpx.MockTransport(lambda req:httpx.Response(410 if "/changes" in req.url.path else 404)))
    with pytest.raises(DriveError,match="INVALID_CURSOR"): drive.changes("old")
    assert drive.verify_reader("folder","file","7")=="denied"
    drive.close()
