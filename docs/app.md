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

## Step 2: the Streamlit page

`src/ml_assistant_rag/ui/app.py` is the page: a model menu, a question box and an Ask button. It
never loads a model or the books; it asks the API (`GET /models`, `POST /ask`) and shows what
comes back. Run it in a second terminal while the API runs in the first:
`uv run streamlit run src/ml_assistant_rag/ui/app.py`, then open http://localhost:8501.

What went wrong first:
- **Clicking Ask did nothing.** The grey text in the box is only a placeholder, so the question
  was empty, and `if st.button("Ask") and question:` silently skipped. I put the box and the
  button in an `st.form`, so they are sent together (Enter works too), and an empty question
  now shows a warning.
- A typo, `result["soruces"]`, would have crashed the page right after the answer.

First real run (batch normalization, `qwen3.5:9b`, **8.9 s**): the answer shows with real math
(μ_B, σ_B, γ, β and the formula z = γ ⊗ x̂ + β), a citation after every sentence, and the 5
sources underneath with book, pages and section. Same 5 sources as the API test.

What I notice:
- When I copy the answer from the page, every math symbol comes out twice ("μBμB"). That's only
  the copy: the page draws the formula once and also keeps a hidden text copy of it for screen
  readers. On screen it looks right.
- 8.9 s here vs 5.4 s in the API test: the time is only the LLM and search, so the difference is
  Ollama (the answers aren't the same length, and the first one may have had the model loaded
  already).

## Step 3: single page numbers and streaming

- **"277-277" → "277"**: `page_range(chunk)` in `api.py` writes one number when a passage starts
  and ends on the same page. `make_sources` builds the source list for both endpoints.
- **Streaming**: the answer now appears word by word instead of all at once.
  - `stream_with_multiple_input` in `generator.py` is like `generate_with_multiple_input`, but
    with `yield`: it hands out the answer in pieces while the LLM writes it (`stream=True` for
    Ollama, `CLAUDE.messages.stream(...).text_stream` for Claude, so the thinking stays hidden).
  - `POST /ask/stream` in `api.py` sends one JSON message per line: first the 5 sources (they
    are known before the LLM starts), then many `text` pieces, then `done` with the seconds.
    `StreamingResponse` sends each line as soon as it's ready. The old `/ask` stays as it was.
  - The page reads the lines with `requests.post(..., stream=True)` and `answer_pieces`, and
    `st.write_stream` grows the answer on screen. The spinner now only covers the search.
- I left out friendly error messages for now. A problem (e.g. Ollama closed) still shows as a
  plain error, and in the middle of a streamed answer the answer just stops.

It works: single pages show as one number, and the answer streams with both `qwen3.5:9b` and
Claude.

How to run it (API first, because the page asks it for the models when it opens):
1. Terminal 1: `uv run uvicorn ml_assistant_rag.api.api:app --port 8000`, wait for
   `Application startup complete`.
2. Terminal 2: `uv run streamlit run src/ml_assistant_rag/ui/app.py`, then
   http://localhost:8501.
3. After changing `api.py` or `generator.py`, restart terminal 1; after changing `ui/app.py`,
   click Rerun on the page.

## Still to do

- [ ] Check `/health` (2,835 chunks, Qwen3-Embedding-0.6B, dense), `/ask` with Haiku, and the two
      error cases (unknown model → 400, empty question → 422)
- [x] Add an empty `src/ml_assistant_rag/api/__init__.py`
- [x] Show a single page as "277" instead of "277-277"
- [x] Stream the answer word by word
- [ ] Clear error messages when Ollama or the Claude API fails (now a plain 500)
- [x] Streamlit page
- [ ] Try the page with a Claude model and with the API stopped (red "isn't running" message)
- [ ] Later: chat history (course M4 `call_llm_with_context`), a book filter
