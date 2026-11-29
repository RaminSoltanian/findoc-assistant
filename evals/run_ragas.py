"""Score faithfulness and context recall with RAGAS."""
import json, sys
from pathlib import Path
from langchain_openai import ChatOpenAI
from ragas import EvaluationDataset, evaluate
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import Faithfulness, LLMContextRecall
from app.config import settings

label = sys.argv[1] if len(sys.argv) > 1 else "m2"
path = Path(f"evals/results/{label}_contexts.jsonl")
rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
rows = [r for r in rows if r["type"] != "out_of_scope"]

dataset = EvaluationDataset.from_list([
    {"user_input": r["question"], "response": r["answer"],
     "retrieved_contexts": r["contexts"], "reference": r["reference"]} for r in rows])

judge = LangchainLLMWrapper(ChatOpenAI(
    base_url=settings.llm_base_url, api_key=settings.llm_api_key,
    model=settings.llm_model, temperature=0))

result = evaluate(dataset, metrics=[Faithfulness(), LLMContextRecall()], llm=judge)
print(result)
result.to_pandas().to_csv(f"evals/results/{label}_ragas.csv", index=False)