from fastapi.testclient import TestClient
from app import main, llm
from app.schemas import Answer, Chunk, Citation, ModelAnswer

client = TestClient(main.app)

FAKE = Answer(answer="25 years", confidence="high", topic="mortgage",
              citations=[Citation(source_doc="cmhc-quick-reference.pdf", page=2)])

def no_search(question, **kwargs):
    return []

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}

def test_ask_returns_fixed_format(monkeypatch):
    monkeypatch.setattr(main, "search", no_search)
    monkeypatch.setattr(main, "ask_llm", lambda q, chunks: (FAKE, {}))
    r = client.post("/ask", json={"question": "Max amortization?"})
    assert r.status_code == 200
    assert set(r.json()) == {"answer", "confidence", "topic", "citations"}
    assert r.json()["citations"][0]["page"] == 2

def test_rejects_empty_question():
    assert client.post("/ask", json={"question": ""}).status_code == 422

def test_rejects_too_long_question():
    assert client.post("/ask", json={"question": "x" * 1001}).status_code == 422

def test_ai_failure_returns_502(monkeypatch):
    def broken(q, chunks):
        raise RuntimeError("AI service down")
    monkeypatch.setattr(main, "search", no_search)
    monkeypatch.setattr(main, "ask_llm", broken)
    assert client.post("/ask", json={"question": "Max amortization?"}).status_code == 502

def test_request_includes_numbered_sources(monkeypatch):
    captured = {}
    class FakeCompletions:
        def parse(self, **kwargs):
            captured.update(kwargs)
            raise RuntimeError("stop here")
    monkeypatch.setattr(llm.client.chat, "completions", FakeCompletions())
    chunks = [Chunk(source_doc="cmhc-quick-reference.pdf", page=2,
                    content="Max amortization is 25 years.", score=0.9)]
    try:
        llm.ask_llm("What is the max amortization?", chunks)
    except RuntimeError:
        pass
    msgs = captured["messages"]
    assert msgs[0]["role"] == "system"
    assert "[S1] (cmhc-quick-reference.pdf, page 2)" in msgs[-1]["content"]
    assert msgs[-1]["content"].endswith("Question: What is the max amortization?")
    assert captured["response_format"] is ModelAnswer