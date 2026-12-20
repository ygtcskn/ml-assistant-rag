import json
import time
from typing import Literal                                                        # NEW

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from ml_assistant_rag.config import EMBEDDING_MODEL, LLM_MODEL, MODELS, SEARCH_METHOD
from ml_assistant_rag.generator import (SYSTEM_PROMPT, TITLES, PaperIndexUnavailable, answer_query,
                                        call_llm_with_context, index_for_scope,
                                        rewrite_query, stream_llm_with_context)    # CHANGED: + SYSTEM_PROMPT
from ml_assistant_rag.search import TOP_K, Scope

CONTEXT_WINDOW = 10                                                               # NEW: like the course's context_window (20 is too much for 8,192 tokens)

app = FastAPI(title="ML Assistant RAG", description="Ask questions about my ML readings; answers cite sources.")


class Message(BaseModel):                                                         # NEW
    """One earlier message of the chat."""
    role: Literal["user", "assistant"]
    content: str


class Question(BaseModel):
    """What the user sends."""
    question: str = Field(min_length=3, max_length=1000)
    model: str = LLM_MODEL
    scope: Scope = "books"
    top_k: int = Field(default=TOP_K, ge=1, le=10)
    history: list[Message] = []                                                   # NEW: the conversation so far, oldest first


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
    search_query: str                                                             # NEW: the question after step C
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
    """Stop with a 400 error if the model isn't one the app offers."""
    if model not in MODELS:
        raise HTTPException(status_code=400, detail=f"Unknown model {model!r}. Choose one of {MODELS}.")


def get_recent_context(q):                                                        # NEW: the course's conversation[-context_window:]
    """The last CONTEXT_WINDOW messages, as plain dictionaries for the LLM."""
    return [message.model_dump() for message in q.history[-CONTEXT_WINDOW:]]


@app.exception_handler(PaperIndexUnavailable)
async def paper_index_unavailable(request, exc):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.get("/health")
def health(scope: Scope = "books"):
    """Is the selected index ready? Without a scope, report the original book index."""
    chunks, _, _ = index_for_scope(scope)
    return {"status": "ok", "chunks": len(chunks), "embedding_model": EMBEDDING_MODEL, "search_method": SEARCH_METHOD}


@app.get("/models")
def models():
    """The models the app may call, and the default one."""
    return {"default": LLM_MODEL, "models": MODELS}


@app.post("/ask", response_model=Answer)
def ask(q: Question):
    """Search the selected sources and return the answer with numbered citations."""
    check_model(q.model)
    start = time.perf_counter()
    recent_context = get_recent_context(q)                                                   # MOVED up
    search_query = rewrite_query(q.question, recent_context, model=q.model)                  # NEW: step C
    kwargs, relevant_data = answer_query(search_query, top_k=q.top_k, model=q.model, scope=q.scope)   # CHANGED
    answer = call_llm_with_context(context=[SYSTEM_PROMPT] + recent_context, **kwargs)["content"]   # CHANGED: system message first, like ChatBot.conversation
    return Answer(question=q.question, search_query=search_query, answer=answer,              # CHANGED
                  sources=make_sources(relevant_data),
                  model=q.model, seconds=round(time.perf_counter() - start, 1))


@app.post("/ask/stream")
def ask_stream(q: Question):
    """Like /ask, but sends the answer piece by piece: one JSON message per line."""
    check_model(q.model)
    start = time.perf_counter()
    recent_context = get_recent_context(q)                                                   # MOVED up
    search_query = rewrite_query(q.question, recent_context, model=q.model)                  # NEW: step C
    kwargs, relevant_data = answer_query(search_query, top_k=q.top_k, model=q.model, scope=q.scope)   # CHANGED
    sources = [source.model_dump() for source in make_sources(relevant_data)]

    def events():
        yield json.dumps({"type": "sources", "sources": sources, "search_query": search_query}) + "\n"   # CHANGED
        for piece in stream_llm_with_context(context=[SYSTEM_PROMPT] + recent_context, **kwargs):   # CHANGED: system message first
            yield json.dumps({"type": "text", "text": piece}) + "\n"
        yield json.dumps({"type": "done", "seconds": round(time.perf_counter() - start, 1)}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")
