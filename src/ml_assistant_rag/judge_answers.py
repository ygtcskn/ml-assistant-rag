import json
import sys

import anthropic
from pydantic import BaseModel

from ml_assistant_rag.config import JUDGE_MODEL, PROJECT_ROOT

ANSWERS_DIR = PROJECT_ROOT / "data" / "answers"
JUDGMENTS_DIR = PROJECT_ROOT / "data" / "judgments"   # git-ignored, like the answers

JUDGE_PROMPT = """You are grading an answer from a study assistant for machine learning books.
Check the answer against each key point. A key point is covered if the answer states the same idea, in any words.
It is not covered if it is missing, only hinted at, or stated wrongly.
Then list any statements in the answer that are factually wrong. Leave the list empty if there are none.
Ignore citation numbers like [1]; they are checked elsewhere.

<QUESTION>
{question}
</QUESTION>

<KEY_POINTS>
{key_points}
</KEY_POINTS>

<ANSWER>
{answer}
</ANSWER>
"""


class KeyPointCheck(BaseModel):
    key_point: str
    reason: str      # where the answer says it, or what is missing
    covered: bool


class Judgment(BaseModel):
    key_points: list[KeyPointCheck]
    wrong_statements: list[str]


client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY from the environment


def judge_answer(row):
    """Ask Claude which key points the answer covers. Returns a dict, or None if Claude declined."""
    prompt = JUDGE_PROMPT.format(
        question=row["question"],
        key_points="\n".join(f"{i}. {point}" for i, point in enumerate(row["key_points"], 1)),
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
    JUDGMENTS_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    with open(JUDGMENTS_DIR / name, "w", encoding="utf-8") as f:
        for row in rows:
            if not row["key_points"]:      # unanswerable: the refusal check already scores these
                continue
            result = {"id": row["id"], "refused": row["refused"], "judge_declined": False,
                      "covered": 0, "total": len(row["key_points"]), "wrong_statements": [], "checks": []}
            if not row["refused"]:         # a refusal covers 0 key points, no API call needed
                judgment = judge_answer(row)
                if judgment is None:
                    result["judge_declined"] = True
                else:
                    result["checks"] = judgment["key_points"]
                    result["covered"] = sum(check["covered"] for check in judgment["key_points"])
                    result["wrong_statements"] = judgment["wrong_statements"]
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
            results.append(result)
            print(f"{row['id']:4} {'refused' if row['refused'] else 'answered':8}  "
                  f"key points {result['covered']}/{result['total']}  wrong {len(result['wrong_statements'])}")

    covered = sum(r["covered"] for r in results)
    total = sum(r["total"] for r in results)
    print(f"\n{model} judged by {JUDGE_MODEL}: {len(results)} answerable questions")
    print(f"  key points covered:  {covered}/{total} ({covered / total:.0%})")
    print(f"  complete answers:    {sum(r['covered'] == r['total'] for r in results)}/{len(results)}")
    print(f"  wrong statements:    {sum(len(r['wrong_statements']) for r in results)}")
    print(f"judgments saved to {JUDGMENTS_DIR / name}")