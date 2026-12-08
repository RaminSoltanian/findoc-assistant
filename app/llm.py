from openai import OpenAI
from app.config import settings
from app.prompts import SYSTEM_PROMPT, FEW_SHOT, RERANK_PROMPT
from app.schemas import Answer, Chunk, Citation, ModelAnswer, RerankResult


client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key, timeout=30)

def format_sources(chunks: list[Chunk]) -> str:
    return "\n\n".join(f"[S{i}] ({c.source_doc}, page {c.page})\n{c.content}"
                       for i, c in enumerate(chunks, start=1))

def to_citations(source_ids: list[str], chunks: list[Chunk]) -> list[Citation]:
    """Turn IDs like "S2" into document + page. Ignore IDs that don't exist."""
    citations, seen = [], set()
    for sid in source_ids:
        n = sid.strip("[] ").upper().lstrip("S")
        if n.isdigit() and 1 <= int(n) <= len(chunks):
            c = chunks[int(n) - 1]
            if (c.source_doc, c.page) not in seen:
                seen.add((c.source_doc, c.page))
                citations.append(Citation(source_doc=c.source_doc, page=c.page))
    return citations

def ask_llm(question: str, chunks: list[Chunk]) -> tuple[Answer, dict]:
    user = f"Sources:\n{format_sources(chunks)}\n\nQuestion: {question}"
    resp = client.chat.completions.parse(
        model=settings.llm_model,
        messages=[{"role": "system", "content": SYSTEM_PROMPT},
                  *FEW_SHOT,
                  {"role": "user", "content": user}],
        response_format=ModelAnswer,
        temperature=0.2,
    )
    msg = resp.choices[0].message
    if msg.parsed is None:
        raise ValueError(msg.refusal or "Model did not return a valid answer")
    m = msg.parsed
    answer = Answer(answer=m.answer, confidence=m.confidence, topic=m.topic,
                    citations=to_citations(m.source_ids, chunks))
    usage = {"input_tokens": resp.usage.prompt_tokens,
             "output_tokens": resp.usage.completion_tokens}
    return answer, usage

def rerank(question: str, chunks: list[Chunk], top_n: int = 5) -> list[Chunk]:
    """Ask the chat model to score each chunk from 0 to 10, and keep the best top_n."""
    if not chunks:
        return []
    passages = "\n\n".join(f"[{i}] {c.content}" for i, c in enumerate(chunks, start=1))
    resp = client.chat.completions.parse(
        model=settings.llm_model,
        messages=[{"role": "system", "content": RERANK_PROMPT},
                  {"role": "user", "content": f"Question: {question}\n\nPassages:\n{passages}"}],
        response_format=RerankResult,
        temperature=0,
    )
    result = resp.choices[0].message.parsed
    if result is None:
        raise ValueError("The reranker did not return scores")
    scores = {s.passage: s.score for s in result.scores}
    order = sorted(range(len(chunks)), key=lambda i: scores.get(i + 1, 0), reverse=True)
    return [chunks[i].model_copy(update={"score": float(scores.get(i + 1, 0))})
            for i in order[:top_n]]

def embed(texts: list[str]) -> list[list[float]]:
    """Turn each text into a vector using the embedding model."""
    resp = client.embeddings.create(model=settings.embed_model, input=texts)
    return [item.embedding for item in resp.data]