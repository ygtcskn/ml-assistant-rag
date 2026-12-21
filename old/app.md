# App notes

How I turn the pipeline into an app: a FastAPI backend that answers questions, and later a
Streamlit page on top of it. The books are copyrighted and `../data` stays out of git, so this app
runs on my own computer only.

The app uses Qwen3-Embedding-4B for dense search and `qwen3.5:9b` in Ollama for answers.
Both run locally. Selecting a Claude model such as Opus sends the question and retrieved
passages to Anthropic and incurs API charges.

## Choosing sources in v0.3.0

The left panel lets you search Books (default), Papers, or All and shows the latest
answer's citations. Changing sources starts a new chat. See [paper setup and retrieval
checks](papers.md) for indexing instructions and the effect on book retrieval.

## The plan

1. **FastAPI** (`../src/ml_assistant_rag/api/api.py`): `/ask` takes a question and a model and sends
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

`../src/ml_assistant_rag/ui/app.py` is the page: a model menu, a question box and an Ask button. It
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

## Step 4: chat history

Streamlit runs `app.py` from top to bottom on every click, so normal variables are forgotten.
`st.session_state` is the one place that survives between runs.

**A: the page remembers.** Only `ui/app.py` changed:
- `st.session_state.messages` is a list of my questions and the answers. Each answer is stored
  with its sources, model and seconds, so old answers are drawn again from the list and the API
  isn't called again.
- `st.chat_message` draws each message as a chat bubble; `st.chat_input` is the box at the
  bottom (it replaces the form, can't send an empty question, and `submit_mode="disable"` greys
  it out while an answer streams). `st.write_stream` gives back the whole text at the end, so it
  can be stored.
- Sources are folded away in an expander under each answer.
- The model menu and a "New chat" button are in the sidebar.

It works: earlier questions and answers stay on the page, and "New chat" starts from zero. The
LLM still sees only the newest question (that's step B).

What I notice: "New chat" throws the old chat away, and a refresh or a Streamlit restart loses
everything too, because `st.session_state` only lives as long as the browser tab.

**Recent chats, saved to disk.** So the old chats aren't lost:
- `../src/ml_assistant_rag/ui/chats.py` (no Streamlit in it): `new_chat_id` (a random uuid),
  `save_chat` writes `data/chats/<id>.json` with `id`, `updated` and `messages`, `load_chats`
  reads them all back, oldest first. `CHATS_DIR` is in `config.py`. `data/` is git-ignored, which
  is right because the answers quote the books.
- In `app.py`, `st.session_state.chats` holds every chat (`{chat id: messages}`, read from disk
  once per tab) and `st.session_state.chat_id` says which one is open.
- After each answer the open chat moves to the end of the dictionary (= top of the list), is
  saved to its file, and `st.rerun()` draws the page again so the sidebar shows it.
- The sidebar lists the chats newest first by their first question, the open one in bold.
  "New chat" keeps the old chat and doesn't make a second empty one.

It works: chats stay in the list after "New chat", a refresh and a Streamlit restart, and
clicking an old chat brings back its answers and sources without calling the API.

**B: the LLM remembers too.** Until now every question reached the LLM alone, so a follow-up
like "And what does it do at inference time?" had no "it". Now the page sends the earlier
messages along. I followed the course's chatbot (M4 `utils.py`, `ChatBot.chat`):
- `answer_query(query, top_k, model)` in `generator.py` is the course's `generator_function`:
  it searches, puts the 5 passages in the prompt and returns `generate_params_dict(...)`, plus
  the chunks for the sources.
- `call_llm_with_context(prompt, context, role, **kwargs)` is the course's function as it is: add
  the prompt to the conversation, call `generate_with_multiple_input`, add the answer.
  `stream_llm_with_context` does the same, but hands out the answer in pieces and adds the whole
  answer at the end. `stream_with_multiple_input` now takes `top_p` too, because
  `generate_params_dict` always sends it.
- In `api.py`, `Question` has a `history` (a list of `Message`, role only `"user"` or
  `"assistant"`), and `get_recent_context` keeps the last `CONTEXT_WINDOW = 10` messages, like
  the course's `conversation[-context_window:]`. The course uses 20, but 20 of my long answers
  plus 5 passages wouldn't fit in Qwen's 8,192 tokens. Both `/ask` and `/ask/stream` call
  `...(context=recent_context, **kwargs)`, like `ChatBot.chat`.
- The passages only go with the newest question. The page keeps just my plain questions and the
  answers, like the course keeps `prompt`, not the prompt with the FAQ.
- I left out the course's system prompt and its "Hi! How can I help you?" greeting: my
  instructions already go with every question in `PROMPT_TEMPLATE`, and Claude doesn't accept a
  `"system"` message in the list.
- On the page, `history` is built before the new question is added, and if the API fails the
  unanswered question is removed again (`messages.pop()`), so two questions never follow each
  other.

It works: in the same chat, "And what does it do at inference time?" after the batch
normalization question gets an answer about batch normalization; asked alone in a new chat, it
doesn't.

What's left: search still sees only the newest question, so a short follow-up can bring back
passages about something else (step C).

## Still to do

- [x] Check `/health` (3,087 chunks, Qwen3-Embedding-4B, dense) and both answer routes with
      local `qwen3.5:9b`, including unknown model (400) and empty question (422) checks.
- [ ] Check `/ask` with Haiku.
- [x] Add an empty `../src/ml_assistant_rag/api/__init__.py`
- [x] Show a single page as "277" instead of "277-277"
- [x] Stream the answer word by word
- [ ] Clear error messages when Ollama or the Claude API fails (now a plain 500)
- [x] Streamlit page
- [ ] Try the page with a Claude model and with the API stopped (red "isn't running" message)
- [x] Use `CLAUDE_EFFORT` for streaming and test both answer routes with simulated Opus responses.
- [ ] Stream a live Haiku answer on the page.
- [ ] Chat history, in three steps:
  - [x] A: the page remembers earlier questions and answers (`st.session_state`, `st.chat_message`,
        `st.chat_input`); the LLM still sees only the newest question
  - [x] A+: recent chats in the sidebar, each chat saved as a JSON file in `../data/chats`
  - [x] B: the LLM remembers too (course M4 `call_llm_with_context`): send the last N questions
        and answers, the 5 passages only with the newest question
  - [ ] C: search understands follow-ups ("what does it do at inference?"): rewrite the
        follow-up into a full question before searching
- [ ] Later: a book filter
