"""Deterministic extraction and location-aware chunks. No remote fetching."""
import hashlib
import io
import unicodedata
from pypdf import PdfReader

MAX_BYTES = 10 * 1024 * 1024
MAX_TEXT = 1024 * 1024

def normalize(value):
    return unicodedata.normalize("NFKC", value).replace("\r\n","\n").replace("\r","\n").strip()

def extract(body: bytes, fmt: str):
    if not body or len(body)>MAX_BYTES:
        raise ValueError("CONTENT_SIZE")
    if fmt == "pdf":
        reader = PdfReader(io.BytesIO(body), strict=True)
        if reader.is_encrypted or len(reader.pages)>100:
            raise ValueError("UNSUPPORTED_PDF")
        pages = [(f"Page {i+1}",normalize(p.extract_text() or "")) for i,p in enumerate(reader.pages)]
    elif fmt == "google_doc":
        text=normalize(body.decode("utf-8",errors="strict"))
        pages=[(f"Section {i+1}",v.strip()) for i,v in enumerate(text.split("\n\n")) if v.strip()]
    else:
        raise ValueError("UNSUPPORTED_FORMAT")
    if not any(v for _,v in pages) or sum(len(v.encode("utf-8")) for _,v in pages)>MAX_TEXT:
        raise ValueError("NO_OR_OVERSIZED_TEXT")
    return pages

def chunks(pages, tokenizer, max_tokens=220, overlap=32):
    result=[]
    for label,body in pages:
        encoded=tokenizer(body,add_special_tokens=False,return_offsets_mapping=True,truncation=False)
        offsets=[(a,b) for a,b in encoded["offset_mapping"] if b>a]
        start=0
        while start<len(offsets):
            end=min(len(offsets),start+max_tokens)
            a,b=offsets[start][0],offsets[end-1][1]
            result.append({"label":label,"start":a,"end":b,"body":body[a:b]})
            if end==len(offsets):
                break
            start=end-overlap
    if not result:
        raise ValueError("EMPTY_CHUNKS")
    return result

def digest(body):
    return hashlib.sha256(body).hexdigest()

def synthetic_pdf(text):
    # ASCII-only synthetic fixtures. Proper xref and page stream, not a fake PDF.
    value=text.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")
    stream=f"BT /F1 10 Tf 40 700 Td ({value}) Tj ET".encode("ascii")
    objs=[b"<< /Type /Catalog /Pages 2 0 R >>",
          b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
          b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 1000 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
          b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
          b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
    out=b"%PDF-1.4\n"; positions=[0]
    for i,obj in enumerate(objs,1):
        positions.append(len(out)); out+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
    xref=len(out)
    out+=f"xref\n0 {len(positions)}\n0000000000 65535 f \n".encode()
    for p in positions[1:]:
        out+=f"{p:010d} 00000 n \n".encode()
    return out+f"trailer\n<< /Size {len(positions)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
