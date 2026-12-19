"""Synthetic real model API journey, no model doubles."""
import json,os,time,uuid
from pathlib import Path
import httpx
out=Path("evidence/runs/api-smoke.json")
with httpx.Client(base_url="http://127.0.0.1:8000",timeout=15) as client:
    login=client.post("/api/v1/sessions",json={"username":"mina","password":os.environ["KW_LOCAL_PASSWORD"]})
    login.raise_for_status();csrf=login.json()["csrf_token"]
    h={"X-CSRF-Token":csrf,"Idempotency-Key":str(uuid.uuid4())}
    start=time.monotonic()
    r=client.post("/api/v1/questions",headers=h,json={"question":"What is the reimbursement deadline?"})
    r.raise_for_status();job=r.json()["job_id"]
    for _ in range(100):
        r=client.get("/api/v1/jobs/"+job);r.raise_for_status();state=r.json()
        if state["state"] in {"succeeded","failed","canceled"}: break
        time.sleep(1)
    record={"job":state,"elapsed_ms":round((time.monotonic()-start)*1000)}
    if state["state"]=="succeeded":
        a=client.get("/api/v1/answers/"+job);a.raise_for_status();answer=a.json();record["answer"]=answer
        if answer["state"]=="answered":
            record["citations"]=[]
            for claim in answer["claims"]:
                for cite in claim["citations"]:
                    r=client.get("/api/v1/answers/"+job+"/citations/"+cite["id"]);r.raise_for_status();record["citations"].append(r.json())
    out.write_text(json.dumps(record,indent=2))
    print(json.dumps(record,indent=2))
    assert record.get("answer",{}).get("state")=="answered" and record.get("citations")
    assert "10" in " ".join(x["text"] for x in record["answer"]["claims"])
