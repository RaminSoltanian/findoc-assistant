import numpy as np
from app.db import connect
from app.llm import embed
from app.schemas import Chunk

def search(question: str, k: int = 5) -> list[Chunk]:
    """Return the k chunks whose meaning is closest to the question."""
    qvec = np.array(embed([question])[0])
    with connect() as conn:
        rows = conn.execute("""
            SELECT d.file_name, c.page, c.content, 1 - (c.embedding <=> %s) AS score
            FROM chunks c JOIN documents d ON d.id = c.document_id
            ORDER BY c.embedding <=> %s
            LIMIT %s""", (qvec, qvec, k)).fetchall()
    return [Chunk(source_doc=r[0], page=r[1], content=r[2], score=r[3]) for r in rows]