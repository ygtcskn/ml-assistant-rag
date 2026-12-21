import os
import re
import tomllib
from pathlib import Path

def find_project_root():
    """Walk up from the current folder until a folder with pyproject.toml is found."""
    cwd = Path.cwd().resolve()
    for folder in (cwd, *cwd.parents):
        if (folder / "pyproject.toml").is_file():
            return folder
    raise FileNotFoundError("Could not find the project root (no pyproject.toml found)")


PROJECT_ROOT = find_project_root()
CONFIG_PATH = PROJECT_ROOT / "config" / "books.toml"
BOOKS_DIR = PROJECT_ROOT / "data" / "books"
PAPERS_DIR = PROJECT_ROOT / "data" / "papers"
TEX_DIR = PAPERS_DIR / "tex"
PAPERS_CONFIG_PATH = PROJECT_ROOT / "config" / "papers.toml"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EMBEDDINGS_DIR = PROJECT_ROOT / "data" / "embeddings"   # one folder per model inside
EMBEDDING_MODEL = "Qwen/Qwen3-Embedding-4B"
RERANK_MODEL = "BAAI/bge-reranker-base"
SEARCH_METHOD = "dense"
LLM_MODEL = "qwen3.5:9b"
JUDGE_MODEL = "claude-opus-5-5"
MODELS = ["qwen3.5:9b", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]   # what the app may call
PUBLIC = os.environ.get("PUBLIC_MODE") == "1"           # True only on the public website
PUBLIC_MODELS = ["claude-haiku-5-5"]                    # the models visitors may use; the rest are locked
QUESTIONS_PER_VISITOR = 5                               # a day, on the public site
QUESTIONS_PER_DAY = 200                                 # all visitors together, protects the API bill
CHATS_DIR = PROJECT_ROOT / "data" / "chats"             # one JSON file per chat
EXAMPLE_CHATS_DIR = PROJECT_ROOT / "examples" / "chats" # example chats everyone sees, also on the public site (tracked by git)
COVERS_DIR = PROJECT_ROOT / "data" / "covers"           # each source's first page as a picture, for the site (no PDFs online)

##### Load book details from config: books.toml

def load_books(config_path=CONFIG_PATH):
    """Read the book settings and return them as a list of dictionaries."""
    with open(config_path, "rb") as f:
        config = tomllib.load(f)
    return config["books"]


def load_papers(config_path=PAPERS_CONFIG_PATH):
    """Read the paper settings, check them, and return them as a list of dictionaries."""
    with open(config_path, "rb") as f:
        papers = tomllib.load(f)["papers"]
    stems = {Path(b["file"]).stem.casefold() for b in load_books()}
    versions = set()
    for paper in papers:
        path = Path(paper["file"])
        version = paper["arxiv_id"]
        if (path.name != paper["file"] or path.suffix != ".pdf"
                or path.stem.casefold() in stems or version in versions
                or not re.fullmatch(r"\d{4}\.\d{4,5}v[1-9]\d*", version)):
            raise ValueError(f"Invalid or duplicate paper entry: {path} ({version})")
        stems.add(path.stem.casefold())
        versions.add(version)
    return papers


if __name__ == "__main__":
    for book in load_books():
        print(book["file"])
        print(f"    {book['title']} | {book['author']} | {book['publisher']}")
        print(f"    pages {book['start_index']}-{book['end_index']}, chapters at level {book['chapter_level']}")
