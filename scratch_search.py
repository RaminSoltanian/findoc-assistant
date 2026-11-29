import sys
from app.retrieval import search

for c in search(sys.argv[1]):
    print(f"{c.score:.3f}  {c.source_doc} p.{c.page}  {c.content[:100]!r}")