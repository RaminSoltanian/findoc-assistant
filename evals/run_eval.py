"""Run the golden set through search + answering and save the results."""
import csv, json, sys
from pathlib import Path
from app.retrieval import search
from app.llm import ask_llm

label = sys.argv[1] if len(sys.argv) > 1 else "m2"
GOLDEN = Path("evals/golden_set.jsonl")
OUT = Path(f"evals/results/{label}.csv")
CONTEXTS = Path(f"evals/results/{label}_contexts.jsonl")

def main():
    cases = [json.loads(l) for l in GOLDEN.read_text(encoding="utf-8").splitlines() if l.strip()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows, contexts = [], []
    for c in cases:
        chunks = search(c["question"], k=5)
        ans, _ = ask_llm(c["question"], chunks)

        expected = c["source_doc"]
        found = {ch.source_doc for ch in chunks}
        cited = {ci.source_doc for ci in ans.citations}
        retrieval_ok = expected is None or expected in found
        citation_ok = (not cited) if expected is None else expected in cited
        topic_ok = ans.topic == c["expected_topic"]
        keywords_ok = all(k.lower() in ans.answer.lower() for k in c["must_include"])

        print(f"{c['id']}  topic {'OK ' if topic_ok else 'BAD'}  search {'OK ' if retrieval_ok else 'BAD'}  "
              f"cited {'OK ' if citation_ok else 'BAD'}  keywords {'OK ' if keywords_ok else 'BAD'}")
        rows.append({
            "id": c["id"], "type": c["type"], "question": c["question"],
            "expected_answer": c["expected_answer"], "actual_answer": ans.answer,
            "citations": "; ".join(f"{x.source_doc} p.{x.page}" for x in ans.citations),
            "actual_topic": ans.topic, "confidence": ans.confidence,
            "topic_ok": topic_ok, "retrieval_ok": retrieval_ok,
            "citation_ok": citation_ok, "keywords_ok": keywords_ok, "manual_correct": "",
        })
        contexts.append({"id": c["id"], "type": c["type"], "question": c["question"],
                         "answer": ans.answer, "reference": c["expected_answer"],
                         "contexts": [ch.content for ch in chunks]})

    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    CONTEXTS.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in contexts), encoding="utf-8")
    print(f"\nSaved {OUT} and {CONTEXTS}. Open the CSV and fill in manual_correct (Y or N).")

if __name__ == "__main__":
    main()