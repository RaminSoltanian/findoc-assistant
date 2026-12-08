import sys
from app.retrieval import search
 
groups = sys.argv[2].split(",") if len(sys.argv) > 2 else ["public"]
for c in search(sys.argv[1], groups=groups):
    print(f"{c.score:.1f}  {c.source_doc} p.{c.page}  {c.content[:100]!r}")
