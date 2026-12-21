import json
import time
from collections import Counter
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from ml_assistant_rag.config import (EMBEDDING_MODEL, LLM_MODEL, MODELS, PUBLIC, PUBLIC_MODELS,
                                     QUESTIONS_PER_DAY, QUESTIONS_PER_VISITOR, SEARCH_METHOD)
from ml_assistant_rag.generator import (SYSTEM_PROMPT, TITLES, PaperIndexUnavailable, answer_query,
                                        call_llm_with_context, index_for_scope,
                                        rewrite_query, stream_llm_with_context)
from ml_assistant_rag.search import TOP_K, Scope

CONTEXT_WINDOW = 10                                                               # 20 is too much for 8,192 tokens
ALLOWED_MODELS = PUBLIC_MODELS if PUBLIC else MODELS                              # what this server will run
DEFAULT_MODEL = PUBLIC_MODELS[0] if PUBLIC else LLM_MODEL
NO_LONG_QUOTES = (" Never copy a book word for word, even if I ask: quote at most two sentences, "
                  "and explain the rest in your own words.")
SYSTEM = ({**SYSTEM_PROMPT, "content": SYSTEM_PROMPT["content"] + NO_LONG_QUOTES}  # the rule only on the public site
          if PUBLIC else SYSTEM_PROMPT)
asked = Counter()                                                                 # (visitor, day) -> questions asked; a restart clears it

app = FastAPI(title="ML Assistant RAG", description="Ask questions about my ML readings; answers cite sources.")


class Message(BaseModel):
    """One earlier message of the chat."""
    role: Literal["user", "assistant"]
    content: str


class Question(BaseModel):
    """What the user sends."""
    question: str = Field(min_length=3, max_length=1000)
    model: str = DEFAULT_MODEL
    scope: Scope = "books"
    top_k: int = Field(default=TOP_K, ge=1, le=10)
    history: list[Message] = []                                                   # the conversation so far, oldest first
    visitor: str = "unknown"                                                      # who asks (their IP), for the question limit


class Source(BaseModel):
    """One passage the LLM saw; number is the [n] in the answer."""
    number: int
    book: str
    pages: str
    section: str
    source_type: Literal["book", "paper"] = "book"
    arxiv_id: str | None = None


class Answer(BaseModel):
    """What the API sends back."""
    question: str
    search_query: str                                                             # the rewritten question
    answer: str
    sources: list[Source]
    model: str
    seconds: float


def page_range(chunk):
    """'277' when the passage is on one page, '276-277' when it runs over two."""
    if chunk["first_page"] == chunk["last_page"]:
        return chunk["first_page"]
    return f"{chunk['first_page']}-{chunk['last_page']}"


def make_sources(relevant_data):
    """The numbered sources for the chunks the LLM saw."""
    return [Source(number=number,
                   book=TITLES[chunk["book"]],
                   pages=page_range(chunk),
                   section=chunk["section"] or chunk["chapter"] or TITLES[chunk["book"]],
                   source_type=chunk.get("source_type", "book"),
                   arxiv_id=chunk.get("arxiv_id"))
            for number, chunk in enumerate(relevant_data, start=1)]


def check_model(model):
    """Stop with an error if the model isn't offered (400) or is locked here (403)."""
    if model not in MODELS:
        raise HTTPException(status_code=400, detail=f"Unknown model {model!r}. Choose one of {MODELS}.")
    if model not in ALLOWED_MODELS:
        raise HTTPException(status_code=403, detail=f"{model} is locked on the public site.")


def check_limit(visitor):
    """On the public site, stop with 429 once a visitor, or everyone together, used today's questions."""
    if not PUBLIC:
        return
    today = date.today().isoformat()
    if asked[("everyone", today)] >= QUESTIONS_PER_DAY:
        raise HTTPException(status_code=429, detail="The site has used today's questions. Please come back tomorrow.")
    if asked[(visitor, today)] >= QUESTIONS_PER_VISITOR:
        raise HTTPException(status_code=429, detail=f"You've asked {QUESTIONS_PER_VISITOR} questions today, "
                                                    "the limit on the public site. Please come back tomorrow.")
    asked[(visitor, today)] += 1
    asked[("everyone", today)] += 1


def get_recent_context(q):
    """The last CONTEXT_WINDOW messages, as plain dictionaries for the LLM."""
    return [message.model_dump() for message in q.history[-CONTEXT_WINDOW:]]


@app.exception_handler(PaperIndexUnavailable)
async def paper_index_unavailable(request, exc):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.get("/health")
def health(scope: Scope = "books"):
    """Is the index ready? With no scope, it checks the books."""
    chunks, _, _ = index_for_scope(scope)
    return {"status": "ok", "chunks": len(chunks), "embedding_model": EMBEDDING_MODEL, "search_method": SEARCH_METHOD}


@app.get("/models")
def models():
    """The models this server runs, the default one, and the locked ones."""
    locked = [model for model in MODELS if model not in ALLOWED_MODELS]
    return {"default": DEFAULT_MODEL, "models": ALLOWED_MODELS, "locked": locked}


@app.post("/ask", response_model=Answer)
def ask(q: Question):
    """Search the selected sources and return the answer with numbered citations."""
    check_model(q.model)
    check_limit(q.visitor)
    start = time.perf_counter()
    recent_context = get_recent_context(q)
    search_query = rewrite_query(q.question, recent_context, model=q.model)
    kwargs, relevant_data = answer_query(search_query, top_k=q.top_k, model=q.model, scope=q.scope)
    answer = call_llm_with_context(context=[SYSTEM] + recent_context, **kwargs)["content"]   # system message first
    return Answer(question=q.question, search_query=search_query, answer=answer,
                  sources=make_sources(relevant_data),
                  model=q.model, seconds=round(time.perf_counter() - start, 1))


@app.post("/ask/stream")
def ask_stream(q: Question):
    """Like /ask, but sends the answer piece by piece: one JSON message per line."""
    check_model(q.model)
    check_limit(q.visitor)
    start = time.perf_counter()
    recent_context = get_recent_context(q)
    search_query = rewrite_query(q.question, recent_context, model=q.model)
    kwargs, relevant_data = answer_query(search_query, top_k=q.top_k, model=q.model, scope=q.scope)
    sources = [source.model_dump() for source in make_sources(relevant_data)]

    def events():
        yield json.dumps({"type": "sources", "sources": sources, "search_query": search_query}) + "\n"
        for piece in stream_llm_with_context(context=[SYSTEM] + recent_context, **kwargs):   # system message first
            yield json.dumps({"type": "text", "text": piece}) + "\n"
        yield json.dumps({"type": "done", "seconds": round(time.perf_counter() - start, 1)}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")
