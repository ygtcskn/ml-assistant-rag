# App notes

How I turn the pipeline into an app: a FastAPI backend that answers questions, and later a
Streamlit page on top of it. The books are copyrighted and `data/` stays out of git, so this app
runs on my own computer only.

## The plan

1. **FastAPI** (`src/ml_assistant_rag/api/api.py`): `/ask` takes a question and a model and sends
   back the answer, its numbered sources and the time it took. Also `/health` and `/models`.
2. **Streamlit**: a question box, a model menu, the answer and the sources underneath. It only
   calls the API, so the embedder isn't loaded twice.
3. Later: stream the answer word by word, chat history, a book filter.

## Step 1: the FastAPI backend

What I added:
- `llm_call_with_sources` in `generator.py`: it searches once and returns the answer together
  with the 5 chunks, so source `[1]` in the answer is exactly chunk 1. (`llm_call` returns only
  the text.)
- `MODELS` in `config.py`: the models the API accepts (`qwen3.5:9b` and the three Claude 5.5
  models). Any other name gets a 400 error.
- `api.py`: `Question`, `Source` and `Answer` describe the JSON in and out, so FastAPI checks
  requests for me. The endpoints are plain `def` because search and the LLM call block.
- Run it with `uv run uvicorn ml_assistant_rag.api.api:app --port 8000`, then test it at
  http://127.0.0.1:8000/docs. No `--reload`, because every reload loads the embedder again.

First run:
- The server started in a few seconds (it loads the embedder, the vectors and BM25 once).
- Opening http://127.0.0.1:8000/ gave **404**. That's expected: there is nothing at `/`, only
  `/docs`, `/health`, `/models` and `/ask`.
- `POST /ask` with "How does batch normalization work?" and `qwen3.5:9b`: an answer in 4 steps
  with a citation after every sentence, then inference with a moving average and the bias not
  being needed, in **5.4 s**. The 5 sources are the same as in my first generation runs:
  Chollet 9.3 Batch normalization (pp. 276-277, 277, 277-278) and Géron (pp. 338-339, 339-340).

What I notice:
- The answer has LaTeX like `$\mu_B$` and Markdown like `**Normalize:**`. In JSON it looks messy,
  but Streamlit can show both properly.
- A chunk on one page shows as "277-277". It would read better as "277".

## Still to do

- [ ] Check `/health` (2,835 chunks, Qwen3-Embedding-0.6B, dense), `/ask` with Haiku, and the two
      error cases (unknown model → 400, empty question → 422)
- [ ] Add an empty `src/ml_assistant_rag/api/__init__.py`
- [ ] Show a single page as "277" instead of "277-277"
- [ ] Clear error messages when Ollama or the Claude API fails (now a plain 500)
- [ ] Streamlit page
