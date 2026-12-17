import json
import sys

import anthropic
from pydantic import BaseModel

from ml_assistant_rag.config import JUDGE_MODEL, PROCESSED_DIR, PROJECT_ROOT   # CHANGED: added PROCESSED_DIR

ANSWER_EVAL_PATH = PROJECT_ROOT / "eval" / "answer_eval.jsonl"   # NEW: key points and details come from here
ANSWERS_DIR = PROJECT_ROOT / "data" / "answers"
JUDGMENTS_DIR = PROJECT_ROOT / "data" / "judgments"   # git-ignored, like the answers

# CHANGED: the judge now sees the passages, and "wrong" is measured against them
# CHANGED: details are checked the same way as key points, in their own list
JUDGE_PROMPT = """You are grading an answer from a study assistant for machine learning books.
The assistant was given the numbered passages below and told to answer only from them.

First, check the answer against each key point. A key point is covered if the answer states the same idea, in any words.
It is not covered if it is missing, only hinted at, or stated wrongly.
Then check each detail the same way. Details are extras from the book; return an empty list if there are none.

Then list the statements in the answer that are wrong: they contradict the passages, or they are false and not in the passages.
A statement that matches the passages is not wrong, even if you would phrase it differently.
Leave the list empty if there are none. Ignore citation numbers like [1]; they are checked elsewhere.

<PASSAGES>
{passages}
</PASSAGES>

<QUESTION>
{question}
</QUESTION>

<KEY_POINTS>
{key_points}
</KEY_POINTS>

<DETAILS>
{details}
</DETAILS>

<ANSWER>
{answer}
</ANSWER>
"""


class PointCheck(BaseModel):          # CHANGED: was KeyPointCheck; now used for key points and details
    point: str
    reason: str      # where the answer says it, or what is missing
    covered: bool


class Judgment(BaseModel):
    key_points: list[PointCheck]
    details: list[PointCheck]         # NEW
    wrong_statements: list[str]


client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY from the environment


def load_all_chunks():                                                       # NEW
    """Every chunk of every book by its id, read straight from data/processed (no embedding model needed)."""
    chunks = {}
    for path in PROCESSED_DIR.glob("*.chunks.jsonl"):
        with open(path, encoding="utf-8") as f:
            for line in f:
                chunk = json.loads(line)
                chunks[chunk["id"]] = chunk
    return chunks


def numbered(points):                                                        # NEW
    """'1. ...' lines for the prompt, or '(none)'."""
    return "\n".join(f"{i}. {point}" for i, point in enumerate(points, 1)) or "(none)"


def judge_answer(row, eval_row, chunks):                                     # CHANGED: added eval_row
    """Ask Claude which key points and details the answer covers. Returns a dict, or None if Claude declined."""
    passages = "\n\n".join(f"[{number}] {chunks[chunk_id]['text']}"            # NEW: the 5 chunks the LLM saw
                           for number, chunk_id in enumerate(row["sources"], 1))
    prompt = JUDGE_PROMPT.format(
        passages=passages,                                                   # NEW
        question=row["question"],
        key_points=numbered(eval_row["key_points"]),                         # CHANGED: from the eval file
        details=numbered(eval_row["details"]),                               # NEW
        answer=row["answer"],
    )
    response = client.messages.parse(
        model=JUDGE_MODEL,
        max_tokens=16000,
        output_config={"effort": "medium"},
        messages=[{"role": "user", "content": prompt}],
        output_format=Judgment,
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        return None
    return response.parsed_output.model_dump()


if __name__ == "__main__":
    model = sys.argv[1]                                             # e.g. qwen3.5:9b
    name = model.replace(":", "_").replace("/", "_") + ".jsonl"     # same name evaluate_answers.py uses
    with open(ANSWERS_DIR / name, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    with open(ANSWER_EVAL_PATH, encoding="utf-8") as f:             # NEW: the answer files hold an old copy
        eval_rows = {r["id"]: r for r in map(json.loads, f)}        #      of the key points, so read them fresh
    chunks = load_all_chunks()                                      # NEW
    JUDGMENTS_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    with open(JUDGMENTS_DIR / name, "w", encoding="utf-8") as f:
        for row in rows:
            eval_row = eval_rows[row["id"]]                         # NEW
            if not eval_row["key_points"]:  # unanswerable: the refusal check already scores these
                continue
            result = {"id": row["id"], "refused": row["refused"], "judge_declined": False,
                      "covered": 0, "total": len(eval_row["key_points"]),                      # CHANGED
                      "details_covered": 0, "details_total": len(eval_row["details"]),         # NEW
                      "wrong_statements": [], "checks": [], "detail_checks": []}               # CHANGED
            if not row["refused"]:         # a refusal covers 0 key points, no API call needed
                judgment = judge_answer(row, eval_row, chunks)      # CHANGED: added eval_row
                if judgment is None:
                    result["judge_declined"] = True
                else:
                    # CHANGED: keep only as many checks as points were sent, so an extra one can't add to the score
                    result["checks"] = judgment["key_points"][:result["total"]]
                    result["covered"] = sum(check["covered"] for check in result["checks"])
                    result["detail_checks"] = judgment["details"][:result["details_total"]]    # NEW
                    result["details_covered"] = sum(check["covered"] for check in result["detail_checks"])
                    result["wrong_statements"] = judgment["wrong_statements"]
                    if (len(judgment["key_points"]), len(judgment["details"])) != (result["total"], result["details_total"]):
                        print(f"  warning: the judge returned a different number of points for {row['id']}")  # NEW
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
            results.append(result)
            print(f"{row['id']:4} {'refused' if row['refused'] else 'answered':8}  "                    # CHANGED
                  f"key points {result['covered']}/{result['total']}  "
                  f"details {result['details_covered']}/{result['details_total']}  "
                  f"wrong {len(result['wrong_statements'])}")

    covered = sum(r["covered"] for r in results)
    total = sum(r["total"] for r in results)
    details_covered = sum(r["details_covered"] for r in results)                                   # NEW
    details_total = sum(r["details_total"] for r in results)                                       # NEW
    print(f"\n{model} judged by {JUDGE_MODEL}: {len(results)} answerable questions")
    print(f"  key points covered:  {covered}/{total} ({covered / total:.0%})")
    print(f"  complete answers:    {sum(r['covered'] == r['total'] for r in results)}/{len(results)}")
    print(f"  details covered:     {details_covered}/{details_total} ({details_covered / details_total:.0%})")  # NEW
    print(f"  wrong statements:    {sum(len(r['wrong_statements']) for r in results)}")
    print(f"judgments saved to {JUDGMENTS_DIR / name}")
