"""Real PostgreSQL lexical + exact pgvector cosine ranking over eligible rows."""
from server.access import ELIGIBLE
from server.db import rows
from server.drive_runtime import reader_scope

def vector_literal(values):
    import math
    if len(values)!=384 or not all(math.isfinite(v) for v in values): raise ValueError("invalid vector")
    return "["+",".join(str(float(v)) for v in values)+"]"

def rank(c,t,p,question,embedding=None,method="hybrid",k=5):
    if method not in ("lexical","hybrid"): raise ValueError("method")
    allowed=reader_scope(c,t,p)
    if allowed==[]: return []
    eligibility=ELIGIBLE if allowed is None else ELIGIBLE+" AND d.id=ANY(CAST(:allowed AS uuid[]))"
    scope={} if allowed is None else {"allowed":allowed}
    base="WITH eligible AS MATERIALIZED ("+eligibility+"""), scoped AS MATERIALIZED (
      SELECT ch.id,ch.body,ch.location_label,ch.start_offset,ch.end_offset,e.document_id,e.version_id,e.acl_generation
      ,ch.search_vector,ch.embedding FROM eligible e JOIN chunk ch ON ch.tenant_id=:t AND ch.version_id=e.version_id) """
    # OR over normalized lexemes is a practical keyword baseline for natural-language questions.
    # No evaluation results were observed when selecting this baseline.
    lex=rows(c,base+""", query AS (
      SELECT to_tsquery('simple',coalesce(string_agg(quote_literal(term),' | '),'')) AS query
      FROM unnest(tsvector_to_array(to_tsvector('english',:q))) AS term)
      SELECT id,body,location_label,start_offset,end_offset,document_id,version_id,acl_generation,
      ts_rank_cd(search_vector,query.query) AS score FROM scoped CROSS JOIN query
      WHERE search_vector @@ query.query ORDER BY score DESC,id LIMIT 20""",t=t,p=p,q=question,**scope)
    sem=[]
    if method=="hybrid":
        sem=rows(c,base+"""SELECT id,body,location_label,start_offset,end_offset,document_id,version_id,acl_generation,
          1-(embedding <=> CAST(:v AS vector)) AS score FROM scoped
          ORDER BY embedding <=> CAST(:v AS vector),id LIMIT 20""",t=t,p=p,v=vector_literal(embedding),**scope)
    candidates={}; scores={}
    for branch in (lex,sem):
        for i,item in enumerate(branch,1):
            key=str(item["id"])
            if branch is sem and item["score"]<.30: continue
            candidates[key]=dict(item); scores[key]=scores.get(key,0)+1/(60+i)
    ordered=sorted(candidates,key=lambda key:(-scores[key],key))
    counts={}; result=[]
    for key in ordered:
        item=candidates[key]; doc=str(item["document_id"])
        if counts.get(doc,0)>=2: continue
        result.append(item); counts[doc]=counts.get(doc,0)+1
        if len(result)>=k: break
    return result

def bounded_context(ranked,max_chars=6000):
    # Conservative character cap, not a verified generation-token budget.
    out=[]; total=0
    for item in ranked:
        if total+len(item["body"])>max_chars: continue
        out.append(item); total+=len(item["body"])
    return out
