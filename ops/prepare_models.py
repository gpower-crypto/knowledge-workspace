"""Explicit local artifact acquisition. No paid or hosted model calls.
Operator must supply immutable upstream revisions and expected GGUF sha256.
"""
import argparse
import hashlib
import re
from pathlib import Path
from huggingface_hub import snapshot_download,hf_hub_download

p=argparse.ArgumentParser()
p.add_argument("--embedding-revision",required=True)
p.add_argument("--generator-repo",default="Qwen/Qwen2.5-1.5B-Instruct-GGUF")
p.add_argument("--generator-file",default="qwen2.5-1.5b-instruct-q4_k_m.gguf")
p.add_argument("--generator-revision",required=True)
p.add_argument("--generator-sha256",required=True)
a=p.parse_args()
for revision in (a.embedding_revision,a.generator_revision):
    if not re.fullmatch("[0-9a-f]{40}",revision): raise SystemExit("immutable 40-character revision required")
if not re.fullmatch("[0-9a-f]{64}",a.generator_sha256): raise SystemExit("expected SHA256 required")
snapshot_download("sentence-transformers/all-MiniLM-L6-v2",revision=a.embedding_revision,local_dir="models/embedding",token=False,ignore_patterns=["*.bin","*.onnx","*.h5","*.ot"])
model=Path(hf_hub_download(a.generator_repo,a.generator_file,revision=a.generator_revision,local_dir="models/generator",token=False))
with model.open("rb") as f: actual=hashlib.file_digest(f,"sha256").hexdigest()
if actual!=a.generator_sha256: raise SystemExit("generator SHA256 mismatch")
print("Artifact downloaded and generator hash matched. Record embedding tree hash, runtime build and actual smoke before claiming compatibility.")
