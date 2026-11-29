import sys
from app.ingest import parse_pdf

for page, text in parse_pdf(sys.argv[1]):
    print(f"===== page {page} =====")
    print(text)