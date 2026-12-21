"""Download the arXiv source (the TeX files) of every paper in papers.toml. LaTeX is never run."""
import hashlib
import time
import urllib.request

from ml_assistant_rag.config import TEX_DIR, load_papers

MAX_BYTES = 64 * 1024 * 1024


def verify_archive(data, paper):
    if not data.startswith(b"\x1f\x8b") or len(data) > MAX_BYTES:
        raise ValueError(f"Unexpected source archive for {paper['arxiv_id']}")
    if hashlib.sha256(data).hexdigest() != paper["sha256"]:
        raise ValueError(f"Source checksum mismatch for {paper['arxiv_id']}. Check the revision.")


def source_path(paper):
    return TEX_DIR / f"{paper['arxiv_id']}.tar.gz"


def download():
    TEX_DIR.mkdir(exist_ok=True, parents=True)
    last_request = None
    for paper in load_papers():
        path = source_path(paper)
        if path.exists():
            verify_archive(path.read_bytes(), paper)
            print(f"Verified {path.name}")
            continue
        if last_request is not None:
            time.sleep(max(0, last_request + 3.2 - time.monotonic()))
        request = urllib.request.Request(
            "https://arxiv.org/src/" + paper["arxiv_id"],
            headers={"User-Agent": "ml-assistant-rag/0.3.0 (local reading list, pinned source files)"},
        )
        last_request = time.monotonic()
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read(MAX_BYTES + 1)
        verify_archive(data, paper)
        with path.open("xb") as f:
            f.write(data)
        print(f"Downloaded {path.name}")


if __name__ == "__main__":
    download()
