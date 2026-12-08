import logging
from fastapi import FastAPI, Header, HTTPException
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
def ask(req: AskRequest, x_user_groups: str = Header(default="public")):
    # M3: a stand-in for real sign-in. In M9, Entra ID provides the user's groups.
    groups = [g.strip() for g in x_user_groups.split(",") if g.strip()] or ["public"]
    try:
        chunks = search(req.question, k=5, groups=groups)
        answer, usage = ask_llm(req.question, chunks)
    except Exception:
        log.exception("Search or LLM call failed")
        raise HTTPException(status_code=502, detail="The AI service failed. Try again.")
    log.info("groups=%s tokens used: %s", groups, usage)
    return answer
