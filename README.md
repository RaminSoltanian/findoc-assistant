# FinDoc Assistant

An AI assistant that answers questions about Canadian banking and mortgage documents, built step by step toward a production-style system: answers with citations, AI agents, evaluations, guardrails and cloud deployment.

> **Status:** Milestone 2 of 12, Document Q&A (done)

---

## What it does today (Milestone 2)

- **Loads PDFs into a vector database.** Each PDF is parsed page by page (tables included), split into chunks of about 1,200 characters, turned into embeddings, and stored in PostgreSQL with pgvector. Unchanged PDFs are skipped on re-load.
- **Answers only from the documents.** For each question, `/ask` finds the 5 most relevant chunks and the model answers from those chunks only.
- **Cites its sources.** Every answer includes citations (document and page). The model only returns source IDs; the code turns them into citations, so the model can't invent a file name or page.
- **Says when it doesn't know.** If the documents don't contain the answer, it says so instead of guessing.
- **Declines off-topic questions.**
- **Measures quality.** A golden set of 20 questions is scored on every milestone, with manual grading plus automatic checks (topic, search, citation, keywords) and RAGAS scores.

---

## How it works

```
question → embedding → 5 closest chunks (pgvector) → numbered sources [S1]…[S5] in the prompt
        → model answers with source IDs → code turns IDs into citations → JSON answer
```

---

## Example

**Request**

```http
POST /ask
Content-Type: application/json

{ "question": "What is the maximum amortization period for a CMHC-insured homeowner purchase loan?" }
```

**Response**

```json
{
  "answer": "The maximum amortization period is 25 years, or 30 years in the case of CMHC Home Start.",
  "confidence": "high",
  "topic": "mortgage",
  "citations": [{ "source_doc": "cmhc-quick-reference.pdf", "page": 2 }]
}
```

**Off-topic question**

```json
{
  "answer": "Sorry, I can only help with banking and mortgage questions.",
  "confidence": "high",
  "topic": "out_of_scope",
  "citations": []
}
```

---

## Getting started

### Prerequisites

- Docker Desktop
- Python 3.12+ (for editing in VS Code; the app runs in Docker)
- In Microsoft Foundry (Azure OpenAI): a chat model deployment (e.g. gpt-4.1-mini) and an embedding deployment (text-embedding-3-small)

### 1. Configure

Copy the example settings and fill in your own values:

```bash
cp .env.example .env
```

```env
LLM_BASE_URL=https://<your-resource>.openai.azure.com/openai/v1/
LLM_API_KEY=<your-key>
LLM_MODEL=<your-chat-deployment-name>
EMBED_MODEL=<your-embedding-deployment-name>
DATABASE_URL=postgresql://findoc:findoc@localhost:5432/findoc
```

`.env` is in `.gitignore`. Never commit real keys.

### 2. Build and start the database

```bash
docker compose build api
docker compose up -d db
```

### 3. Load the documents

Put public PDFs in `data/raw/`, then run:

```bash
docker compose run --rm api python -m app.ingest
```

This prints one line per PDF, for example `load  cmhc-quick-reference.pdf: 9 chunks`. Running it again skips unchanged files.

### 4. Start the API

```bash
docker compose up
```

Open `http://localhost:8000/docs` to try `/ask` in the browser.

### 5. Run the tests

```bash
docker compose run --rm api python -m pytest -v
```

The 10 tests replace the real model and database with fakes, so they are fast and free. GitHub Actions runs them on every push.

### 6. Run the evaluation

```bash
docker compose run --rm api python -m evals.run_eval m2
docker compose run --rm api python -m evals.run_ragas m2
```

Results are saved in `evals/results/`.

---

## Project structure

```
app/
  main.py        API endpoints (/ask, /health)
  retrieval.py   search: finds the chunks closest to the question
  llm.py         calls the AI model: answers, citations, embeddings
  ingest.py      loads PDFs: parse, chunk, embed, store
  db.py          database tables and connection
  schemas.py     request and answer formats (Pydantic)
  prompts.py     system prompt and few-shot example
  config.py      settings loaded from .env
data/raw/        public source documents (not committed)
evals/
  golden_set.jsonl   20 test questions with expected answers and sources
  run_baseline.py    M1 baseline (model only)
  run_eval.py        runs the golden set through search + answering
  run_ragas.py       RAGAS scores: faithfulness and context recall
  results/           CSV results for each milestone
tests/           automated tests
.github/workflows/   CI pipeline
LEARNING_LOG.md  what I tried, what I found, and decisions
```

---

## Evaluation

| Version | Golden set score | RAGAS | Notes |
|---|---|---|---|
| M1: model only, no documents | 13/20 | n/a | Baseline. Mistakes were mostly out-of-date or document-specific facts |
| M2: answers from 3 PDFs with citations | 19/20 | faithfulness _x.xx_, context recall _x.xx_ | Fixed 6 of the 7 M1 failures. q18 still wrong: search didn't find the CMHC chunk |

Each milestone adds a row, so improvements are measured rather than claimed. Details are in [LEARNING_LOG.md](LEARNING_LOG.md).

---

## Roadmap

| # | Milestone | Status |
|---|---|---|
| M1 | LLM API service: structured answers, golden set | Done |
| M2 | Document Q&A: answers from PDFs with citations | Done |
| M3 | Better search: hybrid search, reranking, per-user permissions | Next |
| M4 | Quality gate: evals in CI, tracing and cost tracking | Planned |
| M5 | Single agent: tool calling, read-only SQL, human approval | Planned |
| M6 | MCP tool server | Planned |
| M7 | Multi-agent team: supervisor + specialists | Planned |
| M8 | Guardrails and LLM gateway: injection tests, provider fallback | Planned |
| M9 | Azure deployment with Entra ID sign-in | Planned |
| M10 | .NET agent with Microsoft Agent Framework on Microsoft Foundry | Planned |
| M11 | Governance pack: model card and validation report | Planned |
| M12 | Portfolio and demo | Planned |

---

## Data

This project uses only **public documents** and **synthetic data**. No real customer or employer data is used.

Documents loaded so far (in `data/raw/`, not committed to Git):

| File | Source | What it covers |
|---|---|---|
| `cmhc-quick-reference.pdf` | CMHC | Homeowner quick reference (2025): LTV, amortization, purchase price limits, GDS/TDS, credit score |
| `fcac-down-payment.pdf` | FCAC | Down payment rules and mortgage loan insurance: minimum down payment, premiums, provincial tax |
| `osfi-b20.pdf` | OSFI | Final revised Guideline B-20 letter and annex (2017): qualifying rate, renewals, effective date |

---

## Tech stack

Python · FastAPI · Pydantic · OpenAI SDK (Azure OpenAI via Microsoft Foundry) · PostgreSQL + pgvector · pdfplumber · RAGAS · Docker · GitHub Actions · pytest

---

## License

MIT
