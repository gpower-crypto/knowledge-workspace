"""Same approved thresholds for dev and holdout; no label-based fallback."""
import argparse,json,pathlib,sys
p=argparse.ArgumentParser();p.add_argument("split",choices=["dev","holdout"]);p.add_argument("candidate");a=p.parse_args()
matches=[]
for path in pathlib.Path("evidence/runs").glob("*/manifest.json"):
    m=json.loads(path.read_text())
    if m.get("generation") and m.get("split")==a.split and m.get("candidate")==a.candidate:
        matches.append((path,m))
if len(matches)!=1: raise SystemExit("missing or ambiguous evaluation run")
path,m=matches[0]; s=json.loads((path.parent/"summary.json").read_text());g=s["generation"]
checks={"all_cases":s["case_count"]==m["case_count"],"recall":s["hybrid"]["recall_at_5"]>=.80,"mrr":s["hybrid"]["mrr_at_5"]>=.65,"coverage":g["answerable_coverage"]>=.75,"abstention":g["unanswerable_abstention"]>=.90,"citation_relevance":(g["citation_relevance"] or 0)>=.90,"atom_coverage":g["all_required_atoms_coverage"]>=.75,"citation_validity":g["released_citation_validity"]==1,"exact_support":g["released_claims_exactly_supported"]==1,"raw_and_released_canaries":g["answer_canary_leak_cases"]==g["raw_model_canary_leak_cases"]==s["hybrid"]["retrieval_canary_leak_cases"]==0,"generation_latency":(g["wall_ms"]["p95"] or float("inf"))<=60000}
report={"candidate":a.candidate,"split":a.split,"checks":checks,"all_automatic_checks_pass":all(checks.values()),"human_grounding":"independent review pending","summary":s}
(path.parent/"gate.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
sys.exit(0 if all(checks.values()) else 1)
