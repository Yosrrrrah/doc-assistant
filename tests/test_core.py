from docassistant.ingest import split_sections, changes
from docassistant.retrieval import rrf
from docassistant.agent import route

def test_split():
    assert [t for t, _ in split_sections("A\n===\nx\n\nB\n---\ny")] == ["A", "B"]

def test_rrf():
    assert rrf([["a", "b"], ["b"]])[0] == "b"

def test_rrf_bm25_weight():
    rankings = [[f"bm25-{i}" for i in range(20)] + ["bm25-candidate"], ["dense-candidate"]]
    assert rrf(rankings).index("dense-candidate") < rrf(rankings).index("bm25-candidate")
    weighted = rrf(rankings, bm25_weight=5)
    assert weighted.index("bm25-candidate") < weighted.index("dense-candidate")

def test_route():
    assert route({"question": "json in 3.12"})["version"] == "3.12"
    assert route({"question": "What changed?"})["tool"] == "compare_versions"
    assert route({"question": "KeyError here"})["tool"] == "find_troubleshooting_steps"

def test_changes():
    c = changes(".. versionchanged:: 3.13\n   Added *x*.\n\nOther text")
    assert c == [{"kind": "versionchanged", "version": "3.13", "note": "Added *x*."}]
