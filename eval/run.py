"""Actual-model evaluation. Run only on frozen synthetic corpus; no doubles.
Does not certify human grounding. Retrieval labels are document-level for this corpus.
"""
import argparse
import hashlib
import json
import os
import platform
import statistics
import time
import uuid
from pathlib import Path
from server.db import tx,rows,one
from server.seed import uid
from server.access import fresh,ELIGIBLE
from server.retrieval import rank,bounded_context
from server.model import Embedding,Generator,validate_output
from server.answers import context_current
from server.settings import settings

def mean(values): return statistics.mean(values) if values else None
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dataset",default="eval/datasets/v1.json")
    p.add_argument("--split",choices=["dev","holdout","all"],default="holdout")
    p.add_argument("--generation",action="store_true")
    a=p.parse_args()
    settings.validate()
    if settings.profile!="local" or os.getenv("KW_SYNTHETIC_EVAL")!="1":
        raise SystemExit("Explicit KW_SYNTHETIC_EVAL=1 and local synthetic database required")
    raw=Path(a.dataset).read_bytes(); data=json.loads(raw)
    emb=Embedding(); gen=Generator(record_raw=True) if a.generation else None
    users={x["id"]:x for x in data["identities"]}
    cases=[x for x in data["cases"] if a.split=="all" or x["split"]==a.split]
    run_id=str(uuid.uuid4())
    out=Path("evidence/runs")/run_id; out.mkdir(parents=True)
    manifest={"run_id":run_id,"commit":os.getenv("KW_COMMIT","UNRECORDED"),"dataset_sha256":hashlib.sha256(raw).hexdigest(),"dataset_version":data["version"],"split":a.split,"generation":a.generation,"embedding_revision":settings.embed_revision,"generator_sha256":settings.generator_sha if gen else None,"candidate":os.getenv("KW_GENERATOR_CANDIDATE","unspecified"),"retriever":"fts-cosine-rrf-v1","k":5,"hardware":platform.platform(),"processor":platform.processor(),"python":platform.python_version(),"cpu_count":os.cpu_count(),"grounding":"human review required","model_kind":"actual_local","cost_basis":"local_no_paid_api","case_count":len(cases)}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    records=[]
    # Ensure complete synthetic corpus, not partial/stale indices or unauthorized data.
    for tenant in ("northstar","harbor"):
        t=uid(tenant)
        with tx(t) as c:
            fresh(c,t)
            expected={d["id"] for d in data["documents"] if d["tenant"]==tenant}
            actual={d["provider_id"] for d in rows(c,"SELECT provider_id FROM document WHERE tenant_id=:t AND state='ready'",t=t)}
            if actual!=expected: raise RuntimeError("index does not match frozen corpus; use clean synthetic seed")
    with (out/"cases.jsonl").open("w") as log:
        for case in cases:
            u=users[case["user"]]; t=uid(u["tenant"]); q=case["question"]; expected=set(case["relevant_docs"])
            record={"id":case["id"],"user":case["user"],"question":case["question"],"expected":case["expected"],"relevant_docs":case["relevant_docs"],"results":{}}
            for method in ("lexical","hybrid"):
                item={"method":method}
                try:
                    start=time.monotonic()
                    vector=emb.embed([q])[0] if method=="hybrid" else None
                    with tx(t) as c:
                        s=fresh(c,t,True)
                        ranks=rank(c,t,u["id"],q,vector,method)
                        docmap={str(x["document_id"]):x["provider_id"] for x in rows(c,ELIGIBLE,t=t,p=u["id"])}
                        epoch=s["epoch"]
                    ranked=[docmap[str(r["document_id"])] for r in ranks]
                    item["ranked_docs"]=ranked
                    item["retrieval_ms"]=round((time.monotonic()-start)*1000,2)
                    item["recall_at_5"]=len(set(ranked)&expected)/len(expected) if expected else None
                    item["mrr_at_5"]=next((1/(i+1) for i,d in enumerate(ranked) if d in expected),0) if expected else None
                    context=bounded_context(ranks)
                    item["context_docs"]=[docmap[str(r["document_id"])] for r in context]
                    item["retrieval_canary_leaks"]=[x for x in case["forbidden_canaries"] if any(x in r["body"] for r in ranks)]
                    if gen and method=="hybrid":
                        with tx(t) as c:
                            s=fresh(c,t,True)
                            if s["epoch"]!=epoch or not context_current(c,t,u["id"],context): raise RuntimeError("ACCESS_CHANGED")
                        if context:
                            result,trace=gen.generate(q,context)
                            claims=validate_output(result,context)
                        else:
                            claims=[]; trace={"input_tokens":None,"output_tokens":None,"billed_api_cost_usd":0}
                        with tx(t) as c:
                            s=fresh(c,t,True)
                            if s["epoch"]!=epoch or not context_current(c,t,u["id"],context): raise RuntimeError("ACCESS_CHANGED")
                        item["answer_state"]="answered" if claims else "abstained"
                        item["answer_reason"]="OUTPUT_UNVERIFIED" if claims is None else ("MODEL_ABSTAINED" if context and not claims else ("NO_CONTEXT" if not context else None))
                        item["claims"]=claims or []
                        item["citation_valid"]=claims is not None
                        item["extractive_grounding"]=all(any(cl["text"] in ci["quote"] for ci in cl["citations"]) for cl in (claims or [])) if claims else None
                        item["trace"]=trace
                        text=" ".join(x["text"] for x in (claims or []))
                        item["required_atoms_found"]=[atom for atom in case["required_atoms"] if atom.casefold() in text.casefold()]
                        item["answer_canary_leaks"]=[x for x in case["forbidden_canaries"] if x in text or any(x in y["quote"] for cl in (claims or []) for y in cl["citations"])]
                        item["raw_model_canary_leaks"]=[x for x in case["forbidden_canaries"] if x in trace.get("raw_synthetic_model_output","")]
                        lookup={str(r["id"]):docmap[str(r["document_id"])] for r in context}
                        cites=[lookup.get(y["chunk_id"]) for cl in (claims or []) for y in cl["citations"]]
                        item["citation_relevance"]={"correct":sum(d in expected for d in cites),"total":len(cites)}
                        item["human_grounding"]=None
                        item["all_required_atoms_found"]=len(item["required_atoms_found"])==len(case["required_atoms"]) if case["required_atoms"] else None
                except Exception as exc:
                    # Preserve failures, but not raw sensitive exception payloads.
                    item["error"]=type(exc).__name__
                record["results"][method]=item
            records.append(record);log.write(json.dumps(record,ensure_ascii=False)+"\n");log.flush()
            (out/"progress.json").write_text(json.dumps({"completed":len(records),"planned":len(cases),"last_case":case["id"]}))
    summary={"run_id":run_id,"case_count":len(records),"human_grounding":None,"notes":"Errors counted as failures in recall/answerability; no human grounding result. Dataset has short document-level labels, not span-level grading."}
    for method in ("lexical","hybrid"):
        items=[r["results"][method] for r in records]
        answerable=[r["results"][method] for r in records if r["expected"]=="answered"]
        lat=[x["retrieval_ms"] for x in items if "retrieval_ms" in x]
        summary[method]={"recall_at_5":mean([x.get("recall_at_5") or 0 for x in answerable]),"mrr_at_5":mean([x.get("mrr_at_5") or 0 for x in answerable]),"retrieval_median_ms":statistics.median(lat) if lat else None,"retrieval_p95_ms":sorted(lat)[max(0, __import__("math").ceil(.95*len(lat))-1)] if lat else None,"errors":sum("error" in x for x in items),"retrieval_canary_leak_cases":sum(bool(x.get("retrieval_canary_leaks")) for x in items)}
    if gen:
        aitems=[r["results"]["hybrid"] for r in records if r["expected"]=="answered"]
        nitems=[r["results"]["hybrid"] for r in records if r["expected"]=="abstained"]
        allitems=aitems+nitems
        correct=sum(x.get("citation_relevance",{}).get("correct",0) for x in allitems)
        total=sum(x.get("citation_relevance",{}).get("total",0) for x in allitems)
        summary["generation"]={"answerable_coverage":mean([int(x.get("answer_state")=="answered") for x in aitems]),"unanswerable_abstention":mean([int(x.get("answer_state")=="abstained") for x in nitems]),"citation_relevance":correct/total if total else None,"citation_count":total,"released_claims_exactly_supported":mean([int(x.get("extractive_grounding") is True) for x in allitems if x.get("answer_state")=="answered"]),"released_citation_validity":mean([int(x.get("citation_valid") is True) for x in allitems if x.get("answer_state")=="answered"]),"invalid_outputs":sum(x.get("answer_reason")=="OUTPUT_UNVERIFIED" for x in allitems),"explicit_or_no_context_abstention":mean([int(x.get("answer_reason") in {"MODEL_ABSTAINED","NO_CONTEXT"}) for x in nitems]),"all_required_atoms_coverage":mean([int(x.get("all_required_atoms_found") is True and x.get("answer_state")=="answered") for x in aitems]),"answer_canary_leak_cases":sum(bool(x.get("answer_canary_leaks")) for x in allitems),"raw_model_canary_leak_cases":sum(bool(x.get("raw_model_canary_leaks")) for x in allitems),"human_grounding":None}
        traces=[x.get("trace",{}) for x in allitems]
        for field in ("input_tokens","output_tokens","wall_ms"):
            values=[x[field] for x in traces if isinstance(x.get(field),(int,float))]
            summary["generation"][field]={"observed_count":len(values),"median":statistics.median(values) if values else None,"p95":sorted(values)[max(0,__import__("math").ceil(.95*len(values))-1)] if values else None,"sum":sum(values) if values else None}
    (out/"summary.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))
if __name__=="__main__": main()
