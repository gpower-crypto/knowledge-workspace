"""Resolve immutable public artifacts on the runner; retain actual hashes and release metadata."""
import hashlib,json,os,pathlib,tarfile,zipfile,urllib.request
from huggingface_hub import HfApi,snapshot_download,hf_hub_download
out=pathlib.Path("evidence/runs");out.mkdir(parents=True,exist_ok=True)
api=HfApi()
embed="sentence-transformers/all-MiniLM-L6-v2"
gen="Qwen/Qwen2.5-1.5B-Instruct-GGUF"
er=api.model_info(embed,token=False).sha
info=api.model_info(gen,token=False);gr=info.sha
names=[x.rfilename for x in info.siblings if x.rfilename.lower().endswith("q4_k_m.gguf")]
if len(names)!=1: raise RuntimeError("expected one Q4_K_M file; found "+str(names))
snapshot_download(embed,revision=er,local_dir="models/embedding",token=False,ignore_patterns=["*.bin","*.onnx","*.h5","*.ot","onnx/*","openvino/*","*.tflite","*.msgpack"])
gguf=pathlib.Path(hf_hub_download(gen,names[0],revision=gr,local_dir="models/generator",token=False))
with gguf.open("rb") as f: sha=hashlib.file_digest(f,"sha256").hexdigest()
def fetch(url):
    request=urllib.request.Request(url,headers={"User-Agent":"knowledge-workspace-ci"})
    return urllib.request.urlopen(request,timeout=60)
with fetch("https://api.github.com/repos/ggml-org/llama.cpp/releases/latest") as r: release=json.load(r)
assets=[a for a in release["assets"] if "ubuntu" in a["name"].lower() and "x64" in a["name"].lower() and all(s not in a["name"].lower() for s in ("cuda","vulkan","sycl","rocm","kompute","opencl")) and a["name"].endswith((".tar.gz",".zip"))]
if not assets: raise RuntimeError("No compatible Ubuntu x64 CPU release asset")
asset=assets[0];archive=pathlib.Path("models")/asset["name"]
with fetch(asset["browser_download_url"]) as r,archive.open("wb") as f:
    import shutil
    shutil.copyfileobj(r,f)
with archive.open("rb") as f: runtime_hash=hashlib.file_digest(f,"sha256").hexdigest()
root=pathlib.Path("models/runtime");root.mkdir(exist_ok=True)
if archive.name.endswith(".tar.gz"):
    with tarfile.open(archive) as t: t.extractall(root,filter="data")
else:
    with zipfile.ZipFile(archive) as z:
        for i in z.infolist():
            if not (root/i.filename).resolve().is_relative_to(root.resolve()): raise RuntimeError("invalid zip path")
        z.extractall(root)
server=next(root.rglob("llama-server"));server.chmod(0o755)
manifest={"embedding_repo":embed,"embedding_revision":er,"generator_repo":gen,"generator_revision":gr,"generator_file":names[0],"generator_sha256":sha,"runtime_tag":release["tag_name"],"runtime_asset":asset["name"],"runtime_sha256":runtime_hash,"model_selection":"initial candidate; no quality claim"}
(out/"resolved-models.json").write_text(json.dumps(manifest,indent=2))
with open(os.environ["GITHUB_ENV"],"a") as f:
    for key,value in {"KW_EMBED_REVISION":er,"KW_GENERATOR_SHA256":sha,"KW_EMBED_MODEL_DIR":str(pathlib.Path("models/embedding").resolve()),"KW_GGUF_PATH":str(gguf.resolve()),"KW_LLAMA_SERVER":str(server.resolve()),"LD_LIBRARY_PATH":str(server.parent.resolve())}.items(): f.write(f"{key}={value}\n")
print(json.dumps(manifest))
