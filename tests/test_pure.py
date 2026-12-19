import pytest
from pydantic import ValidationError
from server.ingest import synthetic_pdf,extract,chunks
from server.model import validate_output
from tests.doubles import StubEmbedding

def test_pdf_is_real_text_and_location():
    body=synthetic_pdf("Submit within 10 days. (Keep a receipt.)")
    assert extract(body,"pdf")==[("Page 1","Submit within 10 days. (Keep a receipt.)")]
def test_docs_and_chunk_offsets():
    body="One two three four five six seven eight nine ten."
    spans=chunks(extract(body.encode(),"google_doc"),StubEmbedding.tokenizer,max_tokens=4,overlap=1)
    assert len(spans)==3
    assert all(body[s["start"]:s["end"]]==s["body"] for s in spans)
    assert spans[0]["body"]=="One two three four"
def test_bad_document_rejected():
    with pytest.raises(ValueError): extract(b"", "pdf")
    with pytest.raises(ValueError): extract(b"abc", "html")
    with pytest.raises(ValueError): extract(b"   ", "google_doc")
def test_valid_citation_and_abstention():
    ctx=[{"id":"c1","body":"A receipt is required."}]
    result={"status":"answered","claims":[{"text":"A receipt is required.","citations":[{"chunk_id":"c1","quote":"A receipt is required."}]}]}
    assert validate_output(result,ctx)==result["claims"]
    assert validate_output({"status":"abstained","claims":[]},ctx)==[]
    assert validate_output({"status":"answered","claims":[]},ctx) is None
def test_unknown_id_and_fabricated_quote_rejected():
    ctx=[{"id":"c1","body":"A receipt is required."}]
    for cid,quote in [("c2","A receipt is required."),("c1","A receipt is optional.")]:
        assert validate_output({"status":"answered","claims":[{"text":"A receipt is optional.","citations":[{"chunk_id":cid,"quote":quote}]}]},ctx) is None
def test_extra_model_fields_rejected():
    with pytest.raises(ValidationError):
        validate_output({"status":"answered","claims":[],"tools":["network"]},[])
