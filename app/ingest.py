import hashlib
from pathlib import Path

import numpy as np
import pdfplumber

from app.db import connect, init_db
from app.llm import embed     # un-comment in step 5.1, after you add embed() to llm.py

RAW = Path("data/raw")

def parse_pdf(path):
    """Return a list of (page_number, text). Tables are added as one row per line."""
    pages = []
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            for table in page.extract_tables():
                rows = [" | ".join(cell or "" for cell in row) for row in table]
                text += "\n\nTable:\n" + "\n".join(rows)
            pages.append((number, text.strip()))
    return pages

def chunk_text(text, size=1200, overlap=200):
    """Split text into pieces of up to `size` characters that overlap by `overlap`."""
    text = text.strip()
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            space = text.rfind(" ", start, end)
            if space > start + size // 2:
                end = space            # cut at a space, not in the middle of a word
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - overlap          # step back so the next chunk overlaps this one
    return chunks

def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def ingest_file(conn, path):
    digest = file_hash(path)
    row = conn.execute("SELECT id, sha256 FROM documents WHERE file_name = %s",
                       (path.name,)).fetchone()
    if row and row[1] == digest:
        print(f"skip  {path.name} (unchanged)")
        return

    pieces = [(page, chunk) for page, text in parse_pdf(path) for chunk in chunk_text(text)]

    with conn.transaction():                      # all or nothing for this file
        if row:
            conn.execute("DELETE FROM documents WHERE id = %s", (row[0],))
        doc_id = conn.execute(
            "INSERT INTO documents (file_name, sha256) VALUES (%s, %s) RETURNING id",
            (path.name, digest)).fetchone()[0]
        for i in range(0, len(pieces), 16):       # embed 16 chunks per call
            batch = pieces[i:i + 16]
            vectors = embed([content for _, content in batch])
            for j, ((page, content), vector) in enumerate(zip(batch, vectors)):
                conn.execute(
                    "INSERT INTO chunks (document_id, chunk_index, page, content, embedding) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (doc_id, i + j, page, content, np.array(vector)))
    print(f"load  {path.name}: {len(pieces)} chunks")

def main():
    init_db()
    with connect() as conn:
        for path in sorted(RAW.glob("*.pdf")):
            ingest_file(conn, path)

if __name__ == "__main__":
    main()