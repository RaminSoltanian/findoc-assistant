import logging
from fastapi import FastAPI, HTTPException
from app.schemas import AskRequest, Answer
from app.retrieval import search
from app.llm import ask_llm

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("findoc")
app = FastAPI(title="FinDoc Assistant")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/ask", response_model=Answer)
def ask(req: AskRequest):
    try:
        chunks = search(req.question, k=5)
        answer, usage = ask_llm(req.question, chunks)
    except Exception:
        log.exception("Search or LLM call failed")
        raise HTTPException(status_code=502, detail="The AI service failed. Try again.")
    log.info("tokens used: %s", usage)
    return answer