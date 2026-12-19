"""Download separately resolved public CPU artifacts; no hosted inference."""
import hashlib,json,os,pathlib,tarfile,zipfile,urllib.request,sys
from huggingface_hub import HfApi,snapshot_download,hf_hub_download
out=pathlib.Path("evidence/runs");out.mkdir(parents=True,exist_ok=True)
api=HfApi()
def emit(values):
    with open(os.environ["GITHUB_ENV"],"a") as f:
        for key,value in values.items(): f.write(f"{key}={value}\n")
def digest(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
if sys.argv[1]=="embedding":
    repo="sentence-transformers/all-MiniLM-L6-v2"
    revision="1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    root=pathlib.Path("models/embedding")
    snapshot_download(repo,revision=revision,local_dir=root,token=False,ignore_patterns=["*.bin","*.onnx","*.h5","*.ot","onnx/*","openvino/*","*.tflite","*.msgpack"])
    hashes={str(p.relative_to(root)):digest(p) for p in sorted(root.rglob("*")) if p.is_file() and ".cache" not in p.parts}
    if hashes.get("model.safetensors")!="53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db" or hashes.get("tokenizer.json")!="be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037": raise RuntimeError("embedding artifact mismatch")
    manifest={"embedding_repo":repo,"embedding_revision":revision,"sha256_by_file":hashes}
    (out/"embedding-manifest.json").write_text(json.dumps(manifest,indent=2))
    emit({"KW_EMBED_REVISION":revision,"KW_EMBED_MODEL_DIR":str(root.resolve())})
    print(json.dumps(manifest))
elif sys.argv[1]=="generation":
    variant=sys.argv[2] if len(sys.argv)>2 else "small"
    if variant=="small":
        repo="Qwen/Qwen2.5-1.5B-Instruct-GGUF"
        revision="91cad51170dc346986eccefdc2dd33a9da36ead9"
    elif variant=="strong":
        repo="unsloth/Qwen3-4B-Instruct-2507-GGUF"
        revision=api.model_info(repo,token=False).sha
    else: raise SystemExit("unknown model candidate")
    info=api.model_info(repo,revision=revision,token=False,files_metadata=True)
    names=[x.rfilename for x in info.siblings if x.rfilename.lower().endswith("q4_k_m.gguf")]
    if len(names)!=1: raise RuntimeError("expected one Q4_K_M file")
    gguf=pathlib.Path(hf_hub_download(repo,names[0],revision=revision,local_dir="models/generator",token=False))
    sha=digest(gguf)
    if variant=="small" and sha!="6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e": raise RuntimeError("generator artifact mismatch")
    upstream=next(x for x in info.siblings if x.rfilename==names[0]); expected=getattr(getattr(upstream,"lfs",None),"sha256",None)
    if variant=="strong" and (not expected or expected!=sha): raise RuntimeError("strong candidate upstream hash mismatch")
    tag="b13516"
    asset=f"llama-{tag}-bin-ubuntu-x64.tar.gz"
    url=f"https://github.com/ggml-org/llama.cpp/releases/download/{tag}/{asset}"
    archive=pathlib.Path("models")/asset
    request=urllib.request.Request(url,headers={"User-Agent":"knowledge-workspace-ci"})
    if not archive.exists():
        with urllib.request.urlopen(request,timeout=60) as r,archive.open("wb") as f:
            import shutil
            shutil.copyfileobj(r,f)
    if digest(archive)!="134b9f01012e0fc317a8cea0bf80dc5702a6a1869253f76d30568a967a64e645": raise RuntimeError("runtime artifact mismatch")
    root=pathlib.Path("models/runtime");root.mkdir(exist_ok=True)
    with tarfile.open(archive) as t: t.extractall(root,filter="data")
    server=next(root.rglob("llama-server"));server.chmod(0o755)
    manifest={"generator_repo":repo,"generator_revision":revision,"generator_file":names[0],"generator_sha256":sha,"runtime_tag":tag,"runtime_asset":asset,"runtime_sha256":digest(archive)}
    manifest["variant"]=variant
    (out/f"generation-manifest-{variant}.json").write_text(json.dumps(manifest,indent=2))
    emit({"KW_GENERATOR_SHA256":sha,"KW_GGUF_PATH":str(gguf.resolve()),"KW_LLAMA_SERVER":str(server.resolve()),"LD_LIBRARY_PATH":str(server.parent.resolve())+":"+os.environ.get("LD_LIBRARY_PATH","")})
    print(json.dumps(manifest))
else: raise SystemExit("embedding or generation required")
