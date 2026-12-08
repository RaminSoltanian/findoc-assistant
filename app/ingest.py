import argparse
import csv
import hashlib
from pathlib import Path

import numpy as np
import pdfplumber

from app.db import connect, init_db
from app.llm import embed

RAW = Path("data/raw")
ACCESS_FILE = Path("data/access.csv")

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
    """Split text into pieces of about `size` characters that overlap by `overlap`."""
    text = text.strip()
    if not text:
        return []
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):                       # try not to cut a word in half
            space = text.rfind(" ", start, end)
            if space > start + size // 2:
                end = space
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = end - overlap
    return chunks

def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load_access():
    """Read data/access.csv: which group may see each PDF."""
    if not ACCESS_FILE.exists():
        return {}
    with ACCESS_FILE.open(encoding="utf-8-sig", newline="") as f:
        return {r["file_name"].strip(): r["access_group"].strip() for r in csv.DictReader(f)}

def ingest_file(conn, path, group, size, overlap, force=False):
    digest = file_hash(path)
    row = conn.execute("SELECT id, sha256, access_group FROM documents WHERE file_name = %s",
                       (path.name,)).fetchone()
    if row and row[1] == digest and not force:
        if row[2] != group:                       # same file, new access group
            conn.execute("UPDATE documents SET access_group = %s WHERE id = %s", (group, row[0]))
            print(f"access {path.name}: {row[2]} -> {group}")
        else:
            print(f"skip  {path.name} (unchanged)")
        return

    pieces = [(page, chunk) for page, text in parse_pdf(path)
              for chunk in chunk_text(text, size, overlap)]

    with conn.transaction():                      # all or nothing for this file
        if row:
            conn.execute("DELETE FROM documents WHERE id = %s", (row[0],))
        doc_id = conn.execute(
            "INSERT INTO documents (file_name, sha256, access_group) VALUES (%s, %s, %s) RETURNING id",
            (path.name, digest, group)).fetchone()[0]
        for i in range(0, len(pieces), 16):       # embed 16 chunks per call
            batch = pieces[i:i + 16]
            vectors = embed([content for _, content in batch])
            for j, ((page, content), vector) in enumerate(zip(batch, vectors)):
                conn.execute(
                    "INSERT INTO chunks (document_id, chunk_index, page, content, embedding) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (doc_id, i + j, page, content, np.array(vector)))
    print(f"load  {path.name}: {len(pieces)} chunks, group {group}")

def main():
    parser = argparse.ArgumentParser(description="Load the PDFs in data/raw into the database.")
    parser.add_argument("--size", type=int, default=1200, help="chunk size in characters")
    parser.add_argument("--overlap", type=int, default=200, help="characters shared by neighbouring chunks")
    parser.add_argument("--force", action="store_true", help="reload every PDF, even unchanged ones")
    args = parser.parse_args()

    init_db()
    access = load_access()
    with connect() as conn:
        for path in sorted(RAW.glob("*.pdf")):
            group = access.get(path.name, "restricted")   # not listed = hidden from everyone
            if path.name not in access:
                print(f"warn  {path.name} is not in {ACCESS_FILE}, so only the 'restricted' group can see it")
            ingest_file(conn, path, group, args.size, args.overlap, args.force)

if __name__ == "__main__":
    main()