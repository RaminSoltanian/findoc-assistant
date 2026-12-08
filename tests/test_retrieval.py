from types import SimpleNamespace
 
from fastapi.testclient import TestClient
from app import main, llm
from app.retrieval import rrf, to_or_query
from app.schemas import Answer, Chunk, PassageScore, RerankResult
 
client = TestClient(main.app)
FAKE = Answer(answer="25 years", confidence="high", topic="mortgage", citations=[])
 
def test_or_query_keeps_only_words():
    assert to_or_query("What's the max LTV?") == "What | s | the | max | LTV"
 
def test_rrf_puts_shared_results_first():
    fused = rrf([[1, 2, 3], [3, 4]])
    assert [cid for cid, _ in fused] == [3, 1, 2, 4]   # 3 is in both lists, so it wins
 
def test_rrf_keeps_order_of_a_single_list():
    assert [cid for cid, _ in rrf([[7, 5, 9]])] == [7, 5, 9]
 
def test_rerank_sorts_by_score(monkeypatch):
    class FakeCompletions:
        def parse(self, **kwargs):
            parsed = RerankResult(scores=[PassageScore(passage=1, score=2),
                                          PassageScore(passage=2, score=9)])
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed))])
    monkeypatch.setattr(llm.client.chat, "completions", FakeCompletions())
    chunks = [Chunk(chunk_id=1, source_doc="a.pdf", page=1, content="x", score=0.5),
              Chunk(chunk_id=2, source_doc="b.pdf", page=1, content="y", score=0.4)]
    top = llm.rerank("question", chunks, top_n=1)
    assert [c.source_doc for c in top] == ["b.pdf"]
    assert top[0].score == 9
 
def capture_groups(monkeypatch):
    seen = {}
    def fake_search(question, k=5, groups=("public",), **kwargs):
        seen["groups"] = groups
        return []
    monkeypatch.setattr(main, "search", fake_search)
    monkeypatch.setattr(main, "ask_llm", lambda q, chunks: (FAKE, {}))
    return seen
 
def test_default_user_is_public(monkeypatch):
    seen = capture_groups(monkeypatch)
    client.post("/ask", json={"question": "Max amortization?"})
    assert seen["groups"] == ["public"]
 
def test_groups_header_is_passed_to_search(monkeypatch):
    seen = capture_groups(monkeypatch)
    client.post("/ask", json={"question": "Max amortization?"},
                headers={"X-User-Groups": "public, risk"})
    assert seen["groups"] == ["public", "risk"]
