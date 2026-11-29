from app.ingest import chunk_text
from app.llm import to_citations
from app.schemas import Chunk

def test_short_text_is_one_chunk():
    assert chunk_text("hello world") == ["hello world"]

def test_empty_text_gives_no_chunks():
    assert chunk_text("   ") == []

def test_long_text_is_split_with_overlap():
    text = " ".join(f"word{i}" for i in range(1000))
    chunks = chunk_text(text, size=500, overlap=100)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
    assert chunks[0][-50:] in chunks[1]           # neighbours share text

def test_made_up_source_ids_are_ignored():
    chunks = [Chunk(source_doc="a.pdf", page=2, content="x", score=0.9)]
    cites = to_citations(["S1", "S7", "banana"], chunks)
    assert [(c.source_doc, c.page) for c in cites] == [("a.pdf", 2)]