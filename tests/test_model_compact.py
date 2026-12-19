"""Model-selected compact span IDs are mapped by the server, never invented."""
from server.model import evidence_spans,map_compact,CompactResult,validate_output
def test_server_constructs_exact_citation():
    context=[{"id":"internal-uuid","body":"A receipt is required. Submit within 10 days."}]
    spans=evidence_spans(context)
    result=map_compact(CompactResult(answer="Within 10 days.",source_ids=[2]),spans)
    claims=validate_output(result,context)
    assert claims[0]["citations"]==[{"chunk_id":"internal-uuid","quote":"Submit within 10 days."}]
def test_invalid_or_ambiguous_compact_reference_abstains():
    spans={1:{"chunk_id":"x","quote":"Visible"}}
    assert map_compact(CompactResult(answer="Guess",source_ids=[2]),spans) is None
    assert map_compact(CompactResult(answer="Guess",source_ids=[]),spans) is None
    assert map_compact(CompactResult(answer="",source_ids=[1]),spans) is None
    assert map_compact(CompactResult(answer="Not provided in the given evidence.",source_ids=[1]),spans) is None
    assert map_compact(CompactResult(answer="",source_ids=[]),spans).status=="abstained"
    assert validate_output(None,[]) is None
