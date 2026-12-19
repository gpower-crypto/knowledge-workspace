"""Parse untrusted documents in a bounded Linux subprocess; no network calls."""
import json
import subprocess
import sys
from server.ingest import MAX_BYTES,MAX_TEXT,extract
def extract_bounded(body,fmt):
    if len(body)>MAX_BYTES: raise ValueError("CONTENT_SIZE")
    try:
        result=subprocess.run([sys.executable,"-m","server.extract_isolated",fmt],input=body,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15,check=True)
        if len(result.stdout)>MAX_TEXT*8: raise ValueError("EXTRACTION_LIMIT")
        return [(label,text) for label,text in json.loads(result.stdout)]
    except (subprocess.SubprocessError,ValueError,TypeError,UnicodeError):
        raise ValueError("EXTRACTION_FAILED") from None
if __name__=="__main__":
    import resource
    # Linux/Unix intended host; unsupported platform fails closed rather than silently dropping limits.
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))
    data=sys.stdin.buffer.read(MAX_BYTES+1)
    print(json.dumps(extract(data,sys.argv[1]),ensure_ascii=True))
