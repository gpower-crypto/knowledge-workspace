from server.model import evidence_spans,map_compact,CompactResult,validate_output
import pytest
from pydantic import ValidationError
def test_exact_extract_and_citation():
    context=[{"id":"internal-uuid","body":"A receipt is required. Submit within 10 days."}]
    spans=evidence_spans(context)
    result=map_compact(CompactResult.model_validate({"extracts":[{"source_id":2,"text":"within 10 days"}]}),spans)
    assert validate_output(result,context)==[{"text":"within 10 days","citations":[{"chunk_id":"internal-uuid","quote":"Submit within 10 days."}]}]
def test_invalid_extracts_fail_closed():
    spans={1:{"chunk_id":"x","quote":"Visible evidence"},2:{"chunk_id":"y","quote":"Unrelated words"}}
    for extracts in ([{"source_id":2,"text":"Visible evidence"}],[{"source_id":9,"text":"Visible evidence"}],[{"source_id":1,"text":"invented"}],[{"source_id":1,"text":"Visible"},{"source_id":1,"text":"evidence"}]):
        assert map_compact(CompactResult.model_validate({"extracts":extracts}),spans) is None
    assert map_compact(CompactResult(extracts=[]),spans).status=="abstained"
    assert validate_output(None,[]) is None
    with pytest.raises(ValidationError): CompactResult.model_validate({"extracts":[{"source_id":"1","text":"Visible"}]})
def test_distinct_claims_only_own_evidence():
    spans={1:{"chunk_id":"a","quote":"The form costs 5 euros."},2:{"chunk_id":"b","quote":"The permit lasts 3 days."}}
    result=map_compact(CompactResult.model_validate({"extracts":[{"source_id":1,"text":"5 euros"},{"source_id":2,"text":"3 days"}]}),spans)
    assert [c.citations[0].chunk_id for c in result.claims]==["a","b"]
