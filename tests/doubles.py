"""Test-only dependencies; never selectable by the normal local worker."""
import hashlib
import math
import re

class StubEmbedding:
    @staticmethod
    def tokenizer(text,**kwargs):
        return {"offset_mapping":[m.span() for m in re.finditer(r"\S+",text)]}
    def embed(self,texts):
        result=[]
        for text in texts:
            vec=[0.0]*384
            for word in re.findall(r"\w+",text.lower()):
                vec[int(hashlib.sha256(word.encode()).hexdigest(),16)%384]+=1
            norm=math.sqrt(sum(x*x for x in vec)) or 1
            if not any(vec): vec[0]=1
            result.append([v/norm for v in vec])
        return result

class StubGenerator:
    def __init__(self,mode="valid"):
        self.mode=mode
        self.received=[]
    def generate(self,question,context):
        self.received.extend(context)
        if self.mode=="invalid":
            return {"status":"answered","claims":[{"text":"Hidden data","citations":[{"chunk_id":"not-authorized","quote":"secret"}]}]}, {"test_double":True}
        if self.mode=="abstain" or not context:
            return {"status":"abstained","claims":[]},{"test_double":True}
        c=context[0]
        quote=c["body"][:200]
        return {"status":"answered","claims":[{"text":quote,"citations":[{"chunk_id":str(c["id"]),"quote":quote}]}]}, {"test_double":True}
