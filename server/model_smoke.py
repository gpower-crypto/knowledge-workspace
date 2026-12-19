"""Compatibility evidence, not a quality evaluation."""
import json
import time
from server.model import Embedding,Generator,validate_output
from server.settings import settings
def main():
    settings.validate()
    start=time.monotonic()
    model=Embedding()
    vectors=model.embed(["Expense reimbursement is due within ten days.","A travel policy."])
    assert len(vectors)==2 and all(len(v)==384 for v in vectors)
    ctx=[{"id":"compatibility-1","body":"Reimbursement requests are due within 10 calendar days."}]
    result,trace=Generator().generate("When are requests due?",ctx)
    validated=validate_output(result,ctx)
    if not validated: raise RuntimeError("local generation did not return a valid cited answer")
    print(json.dumps({"embedding_revision":settings.embed_revision,"dimension":384,"generator_sha256":settings.generator_sha,"trace":trace,"elapsed_ms":round((time.monotonic()-start)*1000),"compatibility_only":True},indent=2))
if __name__=="__main__": main()
