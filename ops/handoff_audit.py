"""One-off, read-only handoff. Never print potential secret values."""
import base64, hashlib, json, pathlib, re, subprocess, zipfile
def git(*args): return subprocess.check_output(["git",*args])
patterns={
 "private_library_reference":rb"chatgpt\.com/library\?file_id=|libfile_[0-9a-f]{20,}",
 "private_key":rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
 "github_token":rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})",
 "google_api_key":rb"AIza[A-Za-z0-9_-]{35}",
 "google_oauth_token":rb"(?:ya29\.[A-Za-z0-9_-]{30,}|1//[A-Za-z0-9_-]{35,})",
 "aws_access_key":rb"(?:AKIA|ASIA)[A-Z0-9]{16}",
 "api_secret":rb"(?:sk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{32,}|xox[baprs]-[A-Za-z0-9-]{15,})",
 "jwt_like":rb"eyJ[A-Za-z0-9_-]{12,}\.eyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{15,}",
 "credential_assignment":rb"(?im)^\s*(?:KW_OAUTH_CLIENT_SECRET|KW_CREDENTIAL_KEY|KW_SESSION_SECRET|KW_LOCAL_PASSWORD|KW_DB_PASSWORD|KW_APP_DB_PASSWORD|DATABASE_URL)\s*[:=]\s*[^\r\n]{1,}",
}
# Patterns themselves are in this temporary branch; exclude this script from checks.
objects=git("rev-list","--objects","--all").decode().splitlines()
current={line.split("\t",1)[0].split()[2] for line in git("ls-tree","-r","HEAD").decode().splitlines()}
seen=0; skipped=[]; matches=[]
for line in objects:
    parts=line.split(" ",1)
    if len(parts)!=2: continue
    oid,path=parts
    if path=="ops/handoff_audit.py": continue
    if git("cat-file","-t",oid).strip()!=b"blob": continue
    data=git("cat-file","blob",oid)
    seen+=1
    if len(data)>2_000_000:
        skipped.append({"path":path,"size":len(data)}); continue
    hits=[label for label,p in patterns.items() if re.search(p,data)]
    if hits: matches.append({"path":path,"blob":oid,"current":oid in current,"categories":hits})
report={"tracked_and_historical_blobs_scanned":seen,"skipped":skipped,"findings":matches,"limitations":"Heuristic pattern scan, not certified secret scanning. Binary ZIP internals separately inspected in handoff. Only reachable fetched refs. No secret values emitted."}
print("KW_AUDIT "+json.dumps(report,separators=(",",":")))
def emit(name,data):
    print("KW_ASSET_BEGIN "+name+" "+hashlib.sha256(data).hexdigest()+" "+str(len(data)))
    encoded=base64.b64encode(data).decode()
    for i in range(0,len(encoded),960): print(encoded[i:i+960])
    print("KW_ASSET_END "+name)
browser=pathlib.Path("/tmp/browser")
for name in ("answer-desktop.png","evidence-mobile.png"):
    matches=list(browser.rglob(name)); assert len(matches)==1,name
    emit(name,matches[0].read_bytes())
model=pathlib.Path("/tmp/model")
# Preserve exact evaluation case records, manifests, gates and summaries; exclude service logs,
# package listings and anything unrelated to declared synthetic evidence.
allowed={"cases.jsonl","manifest.json","progress.json","summary.json","gate.json","api-smoke.json","compatibility.json","embedding-manifest.json","generation-manifest-small.json","generation-manifest-strong.json","selected-candidate.txt"}
archive=pathlib.Path("/tmp/verified-eval.zip")
with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in sorted(model.rglob("*")):
        if p.is_file() and p.name in allowed:
            data=p.read_bytes()
            if any(re.search(patterns[k],data) for k in patterns if k not in {"credential_assignment","private_library_reference"}):
                raise RuntimeError("Unexpected secret-like material in selected synthetic evidence: "+p.name)
            z.writestr(str(p.relative_to(model)),data)
emit("verified-eval.zip",archive.read_bytes())
