import logging
import re
 
import numpy as np
 
from app.db import connect
from app.llm import embed, rerank
from app.schemas import Chunk
 
log = logging.getLogger("findoc")
 
def to_or_query(question: str) -> str:
    """Turn a question into a full-text query that matches ANY of its words."""
    words = re.findall(r"[A-Za-z0-9]+", question)
    return " | ".join(words)
 
def vector_search(conn, qvec, groups, limit):
    """Chunks whose meaning is closest to the question (pgvector)."""
    rows = conn.execute("""
        SELECT c.id, d.file_name, c.page, c.content, 1 - (c.embedding <=> %s) AS score
        FROM chunks c JOIN documents d ON d.id = c.document_id
        WHERE d.access_group = ANY(%s)
        ORDER BY c.embedding <=> %s
        LIMIT %s""", (qvec, list(groups), qvec, limit)).fetchall()
    return [Chunk(chunk_id=r[0], source_doc=r[1], page=r[2], content=r[3], score=r[4]) for r in rows]
 
def keyword_search(conn, question, groups, limit):
    """Chunks that share the most words with the question (PostgreSQL full-text search)."""
    query = to_or_query(question)
    if not query:
        return []
    rows = conn.execute("""
        SELECT c.id, d.file_name, c.page, c.content, ts_rank_cd(c.tsv, q) AS score
        FROM chunks c JOIN documents d ON d.id = c.document_id,
             to_tsquery('english', %s) AS q
        WHERE c.tsv @@ q AND d.access_group = ANY(%s)
        ORDER BY score DESC
        LIMIT %s""", (query, list(groups), limit)).fetchall()
    return [Chunk(chunk_id=r[0], source_doc=r[1], page=r[2], content=r[3], score=r[4]) for r in rows]
 
def rrf(result_lists, k=60):
    """Reciprocal rank fusion: merge ranked lists of chunk IDs into one list of (id, score)."""
    scores = {}
    for results in result_lists:
        for rank, chunk_id in enumerate(results, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (k + rank)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)
 
def search(question: str, k: int = 5, groups=("public",), mode: str = "hybrid",
           candidates: int = 20, use_rerank: bool = True) -> list[Chunk]:
    """Find the k best chunks the user is allowed to see."""
    qvec = np.array(embed([question])[0])
    with connect() as conn:
        vec = vector_search(conn, qvec, groups, candidates)
        if mode == "vector":
            merged = vec
        else:
            kw = keyword_search(conn, question, groups, candidates)
            by_id = {c.chunk_id: c for c in vec + kw}
            fused = rrf([[c.chunk_id for c in vec], [c.chunk_id for c in kw]])
            merged = [by_id[cid].model_copy(update={"score": score}) for cid, score in fused]
    if use_rerank:
        try:
            return rerank(question, merged[:candidates], top_n=k)
        except Exception:
            log.exception("Reranking failed; using the search order instead")
    return merged[:k]
