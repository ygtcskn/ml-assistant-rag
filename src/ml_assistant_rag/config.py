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
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EMBEDDINGS_DIR = PROJECT_ROOT / "data" / "embeddings"   # NEW: one folder per model inside
EMBEDDING_MODEL = "Qwen/Qwen3-Embedding-0.6B"   # CHANGED: was BAAI/bge-small-en-v1.5
RERANK_MODEL = "BAAI/bge-reranker-base"
SEARCH_METHOD = "dense"                         # CHANGED: was hybrid+rerank
LLM_MODEL = "qwen3.5:9b"
JUDGE_MODEL = "claude-opus-5-5"
MODELS = ["qwen3.5:9b", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]   # NEW: what the app may call
CHATS_DIR = PROJECT_ROOT / "data" / "chats"             # NEW: one JSON file per chat

##### Load book details from config: books.toml

def load_books(config_path=CONFIG_PATH):
    """Read the book settings and return them as a list of dictionaries."""
    with open(config_path, "rb") as f:
        config = tomllib.load(f)
    return config["books"]

if __name__ == "__main__":
    for book in load_books():
        print(book["file"])
        print(f"    {book['title']} | {book['author']} | {book['publisher']}")
        print(f"    pages {book['start_index']}-{book['end_index']}, chapters at level {book['chapter_level']}")