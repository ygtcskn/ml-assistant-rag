import json
import sys
import time                                                                 # NEW
from collections import defaultdict

from sentence_transformers import CrossEncoder                              # CHANGED: SentenceTransformer no longer needed here

from ml_assistant_rag.config import EMBEDDING_MODEL, PROJECT_ROOT, RERANK_MODEL, SEARCH_METHOD   # CHANGED: added SEARCH_METHOD
from ml_assistant_rag.search import TOP_K, build_bm25, load_index, load_model, search   # CHANGED: added load_model

QUESTIONS_PATH = PROJECT_ROOT / "eval" / "questions.jsonl"
SHOW_TOP = 3 # how many returned chunks to print for miss


def load_questions(path=QUESTIONS_PATH):
    """The test questions, one dictionary per line of the .jsonl file."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def is_right(chunk, answers):
    """Is this chunk from one of the answers' books, on that answer's pages?"""
    for answer in answers:
        first, last = answer["pages"]
        if (chunk["book"] == answer["book"]
            and int(chunk["first_page"]) <= last and int(chunk["last_page"]) >= first):
            return True
    return False


def first_right_rank(results, answers):
    """The rank (1 = top) of the first right chunk in the results, or None if there is none."""
    for rank, (score, chunk) in enumerate(results, start=1):
        if is_right(chunk, answers):
            return rank
    return None


def hit_rate_and_mrr(ranks):
    """Hit@k and MRR for a list of ranks (None = miss)."""
    hit_rate = sum(rank is not None for rank in ranks) / len(ranks)
    mrr = sum(1 / rank for rank in ranks if rank is not None) / len(ranks)
    return hit_rate, mrr


def short(book):
    """'huyen_ai-engineering_1e' -> 'huyen'."""
    return book.split("_")[0]


if __name__ == "__main__":
    method = sys.argv[1] if len(sys.argv) > 1 else SEARCH_METHOD   # CHANGED: was "dense"
    model_name = sys.argv[2] if len(sys.argv) > 2 else EMBEDDING_MODEL   # NEW: second word = the model
    questions = load_questions()
    model = load_model(model_name)                                       # CHANGED
    chunks, vectors = load_index(model_name)                             # CHANGED
    bm25 = build_bm25(chunks)

    reranker = CrossEncoder(RERANK_MODEL) if "rerank" in method else None   # NEW: only load it when needed

    scored = [q for q in questions if q["answers"]] # questions with known answer
    unanswerable = [q for q in questions if not q["answers"]]
    start = time.perf_counter()  # NEW
    results = {q["id"]: search(method, q["question"], model, bm25, reranker, chunks, vectors) for q in
               questions}  # CHANGED: added reranker
    ms_per_question = (time.perf_counter() - start) * 1000 / len(questions)  # NEW
    ranks = {q["id"]: first_right_rank(results[q["id"]], q["answers"]) for q in scored}

    groups = defaultdict(list) # group name: ranks of its questions
    for q in scored:
        rank = ranks[q["id"]]
        groups["all"].append(rank)
        groups[f"source: {q['source']}"].append(rank)
        groups[f"book: {'+'.join(sorted({short(a['book']) for a in q['answers']}))}"].append(rank)
        groups[f"type: {q['type']}"].append(rank)

    print(f"{method} ({model_name}), top {TOP_K}, {len(scored)} questions with an answer")  # CHANGED: model_name
    print(f"{ms_per_question:.0f} ms per question")                                               # NEW
    print(f"{'':28}{'questions':>10}{'Hit@' + str(TOP_K):>8}{'MRR':>7}")
    for name in sorted(groups, key=lambda name: (name != "all", name)):  # "all" first, then A-Z
        group_ranks = groups[name]
        hit_rate, mrr = hit_rate_and_mrr(group_ranks)
        print(f"{name:28}{len(group_ranks):>10}{hit_rate:>8.0%}{mrr:>7.2f}")

    rank_counts = [sum(rank == r for rank in ranks.values()) for r in range(1, TOP_K + 1)]
    misses = [q for q in scored if ranks[q["id"]] is None]
    print(f"\nfirst right chunk at rank 1..{TOP_K}: {rank_counts}, missed: {len(misses)}")

    for q in misses:
        expected = "; ".join(f"{short(a['book'])} pp. {a['pages'][0]}-{a['pages'][1]}" for a in q["answers"])
        print(f"\nMISS {q['id']} ({q['type']}): {q['question']}")
        print(f"    expected: {expected}")
        for score, chunk in results[q["id"]][:SHOW_TOP]:
            print(f"    got {score:.3f}  {short(chunk['book']):8} pp. {chunk['first_page']}-{chunk['last_page']}  "
                  f"{chunk['section'] or chunk['chapter']!r:.60}")

    for q in unanswerable:
        score, chunk = results[q["id"]][0]
        print(f"\nNO ANSWER {q['id']}: {q['question']}")
        print(f"    best score {score:.3f}: {short(chunk['book'])} pp. {chunk['first_page']}-{chunk['last_page']}  "
              f"{chunk['section'] or chunk['chapter']!r:.60}")
