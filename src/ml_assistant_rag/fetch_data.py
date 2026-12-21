"""Download what the site needs (chunks, vectors, covers, the embedding map) from the private dataset on Hugging Face.

Runs once when the server starts. It needs two settings on the server:
    DATA_REPO  the dataset, e.g. your-name/ml-assistant-rag-data
    HF_TOKEN   a token that can read it (Hugging Face's library reads this one by itself)
"""
import os

from huggingface_hub import snapshot_download

from ml_assistant_rag.config import PROJECT_ROOT


def fetch_data(target=PROJECT_ROOT / "data"):
    """Copy the dataset's files into target, in the same folders as on this PC (processed/, embeddings/, ...)."""
    repo = os.environ.get("DATA_REPO")
    if not repo:
        raise RuntimeError("Set DATA_REPO to the dataset's name, e.g. your-name/ml-assistant-rag-data")
    snapshot_download(repo_id=repo, repo_type="dataset", local_dir=target)
    print(f"downloaded {repo} into {target}")


if __name__ == "__main__":
    fetch_data()
