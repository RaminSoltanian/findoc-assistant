import sys
from app.db import connect
from app.retrieval import keyword_search
 
with connect() as conn:
    for c in keyword_search(conn, sys.argv[1], ["public", "risk"], 5):
        print(f"{c.score:.2f}  {c.source_doc} p.{c.page}  {c.content[:80]!r}")
