import json                                                                       # NEW
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse                                   # NEW
from pydantic import BaseModel, Field

from ml_assistant_rag.config import EMBEDDING_MODEL, LLM_MODEL, MODELS, SEARCH_METHOD
from ml_assistant_rag.generator import (CHUNKS, PROMPT_TEMPLATE, TITLES, format_relevant_data,     # CHANGED
                                        get_relevant_data, llm_call_with_sources,
                                        stream_with_multiple_input)
from ml_assistant_rag.search import TOP_K

app = FastAPI(title="ML Assistant RAG", description="Ask questions about my ML readings; answers cite sources.")


class Question(BaseModel):
    """What the user sends."""
    question: str = Field(min_length=3, max_length=1000)
    model: str = LLM_MODEL
    top_k: int = Field(default=TOP_K, ge=1, le=10)


class Source(BaseModel):
    """One passage the LLM saw; number is the [n] in the answer."""
    number: int
    book: str
    pages: str
    section: str


class Answer(BaseModel):
    """What the API sends back."""
    question: str
    answer: str
    sources: list[Source]
    model: str
    seconds: float


def page_range(chunk):                                                            # NEW (improvement 1)
    """'277' when the passage is on one page, '276-277' when it runs over two."""
    if chunk["first_page"] == chunk["last_page"]:
        return chunk["first_page"]
    return f"{chunk['first_page']}-{chunk['last_page']}"


def make_sources(relevant_data):                                                  # NEW: /ask and /ask/stream both use it
    """The numbered sources for the chunks the LLM saw."""
    return [Source(number=number,
                   book=TITLES[chunk["book"]],
                   pages=page_range(chunk),
                   section=chunk["section"] or chunk["chapter"])
            for number, chunk in enumerate(relevant_data, start=1)]


def check_model(model):                                                           # NEW: moved out of ask(), both endpoints use it
    """Stop with a 400 error if the model isn't one the app offers."""
    if model not in MODELS:
        raise HTTPException(status_code=400, detail=f"Unknown model {model!r}. Choose one of {MODELS}.")


@app.get("/health")
def health():
    """Is the API up, and what did it load?"""
    return {"status": "ok", "chunks": len(CHUNKS), "embedding_model": EMBEDDING_MODEL, "search_method": SEARCH_METHOD}


@app.get("/models")
def models():
    """The models the app may call, and the default one."""
    return {"default": LLM_MODEL, "models": MODELS}


@app.post("/ask", response_model=Answer)
def ask(q: Question):
    """Search the books, ask the LLM, return the answer with its numbered sources."""
    check_model(q.model)                                                          # CHANGED: was the if-block here
    start = time.perf_counter()
    answer, relevant_data = llm_call_with_sources(q.question, model=q.model, top_k=q.top_k)
    return Answer(question=q.question, answer=answer, sources=make_sources(relevant_data),   # CHANGED: make_sources
                  model=q.model, seconds=round(time.perf_counter() - start, 1))


@app.post("/ask/stream")                                                          # NEW (improvement 3)
def ask_stream(q: Question):
    """Like /ask, but sends the answer piece by piece: one JSON message per line."""
    check_model(q.model)
    start = time.perf_counter()
    relevant_data = get_relevant_data(q.question, top_k=q.top_k)
    prompt = PROMPT_TEMPLATE.format(query=q.question, document=format_relevant_data(relevant_data))
    sources = [source.model_dump() for source in make_sources(relevant_data)]

    def events():
        yield json.dumps({"type": "sources", "sources": sources}) + "\n"
        for piece in stream_with_multiple_input([{"role": "user", "content": prompt}],
                                                temperature=0, model=q.model):
            yield json.dumps({"type": "text", "text": piece}) + "\n"
        yield json.dumps({"type": "done", "seconds": round(time.perf_counter() - start, 1)}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")