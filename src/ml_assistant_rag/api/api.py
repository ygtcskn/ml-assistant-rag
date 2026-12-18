import time

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ml_assistant_rag.config import EMBEDDING_MODEL, LLM_MODEL, MODELS, SEARCH_METHOD
from ml_assistant_rag.generator import CHUNKS, TITLES, llm_call_with_sources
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


@app.get("/health")
def health():
    """Is the API up, and what did it load?"""
    return {"status": "ok", "chunks": len(CHUNKS), "embedding_model": EMBEDDING_MODEL, "search_method": SEARCH_METHOD}


@app.get("/models")
def models():
    """The models the app may call, and the deafult one."""
    return {"default": LLM_MODEL, "models": MODELS}


@app.post("/ask", response_model=Answer)
def ask(q: Question):
    """Search the books, ask the LLM, return the answer with its numbered sources."""
    if q.model not in MODELS:
        raise HTTPException(status_code=400, detail=f"Unknown model {q.model!r}. Choose one of {MODELS}.")
    start = time.perf_counter()
    answer, relevant_data = llm_call_with_sources(q.question, model=q.model, top_k=q.top_k)
    sources = [Source(number=number,
                       book=TITLES[chunk["book"]],
                       pages=f"{chunk['first_page']}-{chunk['last_page']}",
                       section=chunk["section"] or chunk["chapter"])
               for number, chunk in enumerate(relevant_data, start=1)]
    return Answer(question=q.question, answer=answer, sources=sources, model=q.model, seconds=round(time.perf_counter() - start, 1))
