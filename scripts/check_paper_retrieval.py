"""Check the current dense index in isolation and with competing sources. No LLM calls."""
import argparse
import json

from ml_assistant_rag.config import PROJECT_ROOT
from ml_assistant_rag.evaluate import first_right_rank, hit_rate_and_mrr, load_questions
from ml_assistant_rag.search import TOP_K, dense_search, load_index, load_model


def check():
    model = load_model()
    indexes = {scope: load_index(scope=scope) for scope in ("books", "papers", "all")}
    results = {}
    for scope, filename in (("books", "questions.jsonl"), ("papers", "paper_questions.jsonl")):
        questions = load_questions(PROJECT_ROOT / "eval" / filename)
        for group in (scope, "all"):
            rows = {}
            for q in questions:
                ranked = dense_search(q["question"], model, *indexes[group])
                rank = first_right_rank(ranked, q["answers"]) if q["answers"] else None
                rows[q["id"]] = {"rank": rank, "top5": [c["id"] for _, c in ranked]}
            ranks = [rows[q["id"]]["rank"] for q in questions if q["answers"]]
            hit, mrr = hit_rate_and_mrr(ranks)
            hits = sum(r is not None for r in ranks)
            misses = [q["id"] for q in questions if q["answers"] and not rows[q["id"]]["rank"]]
            print(f"{scope} questions in {group}: Hit@{TOP_K} {hits}/{len(ranks)} ({hit:.1%}), "
                  f"MRR@{TOP_K} {mrr:.3f}. Misses: {misses}", flush=True)
            results[f"{scope}_in_{group}"] = rows
        separate = results[f"{scope}_in_{scope}"]
        combined = results[f"{scope}_in_all"]
        changed = sum(row["top5"] != combined[key]["top5"] for key, row in separate.items())
        lost = [key for key, row in separate.items() if row["rank"] and not combined[key]["rank"]]
        print(f"Changed top {TOP_K} including unlabeled questions: {changed}/{len(questions)}. "
              f"Lost labeled hits: {lost}", flush=True)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=str, help="Optional JSON file for ranks and source IDs")
    args = parser.parse_args()
    results = check()
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
