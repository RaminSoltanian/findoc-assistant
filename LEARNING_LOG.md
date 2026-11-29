# FinDoc learning log

Newest entries at the top.

---

## 2026-11-28: M2 in progress, parsing PDFs

**What I did:** Added `parse_pdf()` to `app/ingest.py` and ran `scratch_parse.py` on cmhc-quick-reference.pdf, inside the `api` container.

**Result:**
- Text came out for all 3 pages.
- The interest rate shows as "5.25 per cent", not "5.25%".

**Problem found:** The keyword check looks for exact text. If the model copies the document's wording ("5.25 per cent"), a check for "5.25%" fails even though the answer is right.

**Fix:** Changed must_include to plain numbers in `evals/golden_set.jsonl`, so the keyword check passes whether the answer says "%" or "per cent":
- q11: ["39", "44"]
- q12: ["5.25"]
- q14: ["80", "25 years"]

**How the data is stored:**
The parsed data is stored in 2 tables, `documents` and `chunks`, with a one-to-many relationship: one document has many chunks.
- `documents`: one row per PDF.
  - Columns: `id`, `file_name`, `sha256` (a fingerprint of the file), `loaded_at`.
  - The fingerprint lets ingest skip PDFs that haven't changed.
- `chunks`: many rows per PDF. Each row is about 1,200 characters of text.
  - Columns: `id`, `document_id` (foreign key to `documents`), `chunk_index` (position in the document), `page`, `content` (the text), `embedding` (1,536 numbers that capture the meaning).
  - Deleting a document deletes its chunks.
- Search: turn the question into an embedding, then use SQL to find the 5 chunks whose embeddings are closest (pgvector's `<=>` operator, with an HNSW index to make it fast).

**Pages vs chunks:**
- Pages come from the PDF itself. `parse_pdf` reads them one by one and keeps each page's number.
- Chunk size is something I set: how much text goes into each row of `chunks`. It's set in `chunk_text` in `app/ingest.py`:
  `def chunk_text(text, size=1200, overlap=200):`
  - `size`: the most characters a chunk can hold.
  - `overlap`: how many characters each chunk repeats from the one before it, so a sentence cut at a boundary still appears whole in one of the two chunks.
- Chunking runs on each page separately, so a chunk never mixes two pages and always has one page number for its citation.

**How to read the parsed tables:**
- `parse_pdf` puts ` | ` between the cells of a row and starts each new row on a new line.
- The text inside a cell has its own line breaks, so one row runs over many lines and you can't see where it ends.
- To find the rows, count the `|`. Each CMHC table row has 4 cells (the row name plus 3 loan types), so each row has exactly 3 `|`. After the 3rd `|` comes the last cell, and the next row starts after it.
- A row that starts with ` | ` has an empty first cell, meaning its row name was lost.
**Next step:** Step 4, split the page text into chunks.

---

## 2026-11-24: M1 baseline (model only, no documents)

**What I did:** Ran the 20-question golden set against `/ask` using gpt-4.1-mini, with no documents. Graded every answer by hand against the source PDFs (FCAC down payment page, CMHC quick reference, OSFI B-20 letter).

**Result:**
- **Manual score: 13/20**
- Topic classification: 20/20 (including both off-topic refusals)
- Passed both automatic checks (topic + keywords): 12/20

**What went wrong (7 answers):**
- **Out-of-date rules:**
  - q10: said 25 years only, missed the 30-year CMHC Home Start option
  - q12: gave an older qualifying rate instead of "contract + 2% or 5.25%"
  - q18: said $1M, but the current limit is under $1.5M, and it didn't notice the FCAC vs CMHC conflict
- **Wrong document details:**
  - q07: named British Columbia instead of Ontario, and said the tax can be added to the mortgage (it can't)
  - q14: said 85% LTV instead of 80%
  - q15: said June 1, 2021 instead of January 1, 2018
- **Opposite of the regulation:**
  - q16: said banks must re-apply the qualifying rate at renewal; B-20 says they are not expected to

**Other observations:**
- The keyword check marked one partly correct answer (q09) as failed. It's a rough filter; manual grading is the real score for now.
- Confidence on the wrong answers: <check the CSV: were any marked "high"?>

**Decision / next step:** The mistakes are mostly out-of-date or document-specific facts, which is what answering from the PDFs should fix. In M2: build document Q&A with citations, re-run this golden set, and compare against 13/20.