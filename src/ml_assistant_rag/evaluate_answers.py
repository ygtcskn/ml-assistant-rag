import json
import re
import sys
import time

from ml_assistant_rag.config import LLM_MODEL, PROJECT_ROOT
from ml_assistant_rag.evaluate import is_right, load_questions
from ml_assistant_rag.generator import (PROMPT_TEMPLATE, format_relevant_data, generate_params_dict,
                                        generate_with_single_input, get_relevant_data)

ANSWER_EVAL_PATH = PROJECT_ROOT / "eval" / "answer_eval.jsonl"
ANSWERS_DIR = PROJECT_ROOT / "data" / "answers"   # git-ignored: the answers quote the books
CITATION = re.compile(r"\[(\d+)\]")               # finds [1], [2], ... in an answer
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?!\[\d)")  # like chunker.py, but "node. [1]" stays one sentence


def is_refusal(answer):
    """Did the model say it couldn't find the answer? (Any wording, straight or curly apostrophe.)"""
    text = answer.lower().replace("’", "'")
    return "couldn't find" in text or "could not find" in text


def sentences(answer):
    """The answer's sentences and list items, skipping bits that are only citations or headings."""
    pieces = []
    for line in answer.splitlines():
        for piece in SENTENCE_END.split(line):
            if len(CITATION.sub("", piece).strip()) >= 20:
                pieces.append(piece)
    return pieces


def citation_scores(answer, relevant_data, answers):
    """Which sources the answer cites, and how well it cites."""
    cited = {int(number) for number in CITATION.findall(answer)}
    valid = [n for n in cited if 1 <= n <= len(relevant_data)]
    pieces = sentences(answer)
    return {
        "cited": sorted(cited),
        "bad_numbers": sorted(n for n in cited if n not in valid),        # e.g. [7] when there are 5 sources
        "cited_share": sum(bool(CITATION.search(p)) for p in pieces) / len(pieces) if pieces else 0.0,
        "right_source_cited": any(is_right(relevant_data[n - 1], answers) for n in valid),
    }


def answer_question(question, model):
    """Search, build the prompt, ask the LLM. Returns the answer, the 5 chunks and the seconds the LLM took."""
    relevant_data = get_relevant_data(question)
    prompt = PROMPT_TEMPLATE.format(query=question, document=format_relevant_data(relevant_data))
    kwargs = generate_params_dict(prompt, temperature=0, model=model)
    start = time.perf_counter()
    answer = generate_with_single_input(**kwargs)["content"]
    return answer, relevant_data, time.perf_counter() - start


def score_answer(q, answer, relevant_data):
    """Should it have refused, did it, and if it answered, how did it cite?"""
    in_passages = any(is_right(chunk, q["answers"]) for chunk in relevant_data)
    refused = is_refusal(answer)
    scores = {"in_passages": in_passages, "refused": refused,
              "refusal_right": refused == (not in_passages)}
    if in_passages and not refused:
        scores.update(citation_scores(answer, relevant_data, q["answers"]))
    return scores


def answers_file(model):
    """data/answers/<model>.jsonl; ':' isn't allowed in Windows file names, so qwen3.5:9b -> qwen3.5_9b."""
    return ANSWERS_DIR / f"{model.replace(':', '_').replace('/', '_')}.jsonl"


if __name__ == "__main__":
    model = sys.argv[1] if len(sys.argv) > 1 else LLM_MODEL
    questions = {q["id"]: q for q in load_questions()}
    rows = load_questions(ANSWER_EVAL_PATH)
    ANSWERS_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    with open(answers_file(model), "w", encoding="utf-8") as f:
        for row in rows:
            q = questions[row["id"]]
            answer, relevant_data, seconds = answer_question(q["question"], model)
            scores = score_answer(q, answer, relevant_data)
            result = {"id": q["id"], "question": q["question"], "answer": answer, "seconds": round(seconds, 1),
                      "sources": [chunk["id"] for chunk in relevant_data],
                      "key_points": row["key_points"], **scores}
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
            results.append(result)

            line = (f"{q['id']:4} {seconds:5.1f} s  {'refused' if scores['refused'] else 'answered':8}  "
                    f"{'ok' if scores['refusal_right'] else 'WRONG'}")
            if "cited" in scores:
                line += (f"  cited {scores['cited']}  share {scores['cited_share']:.0%}  "
                         f"right source {scores['right_source_cited']}")
            print(line)

    answered = [r for r in results if "cited" in r]
    print(f"\n{model}: {len(results)} questions, {sum(r['seconds'] for r in results):.0f} s in all")
    print(f"  refusal right:        {sum(r['refusal_right'] for r in results)}/{len(results)}")
    if answered:
        print(f"  sentences with [n]:   {sum(r['cited_share'] for r in answered) / len(answered):.0%} (average)")
        print(f"  right source cited:   {sum(r['right_source_cited'] for r in answered)}/{len(answered)}")
        print(f"  bad numbers:          {sum(len(r['bad_numbers']) for r in answered)}")
    print(f"answers saved to {answers_file(model)}")
