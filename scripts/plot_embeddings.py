import time

import numpy as np
import plotly.express as px
from sklearn.manifold import TSNE

from ml_assistant_rag.config import EMBEDDING_MODEL, PROJECT_ROOT, load_books
from ml_assistant_rag.embedder import load_vectors, model_folder
from ml_assistant_rag.processed_books import load_chunks

PLOTS_DIR = PROJECT_ROOT / "data" / "plots"   # inside data/, so it stays out of git
PERPLEXITY = 30   # about how many neighbours t-SNE looks at for each chunk

vectors = []
info = {"book": [], "chapter": [], "section": [], "pages": [], "start": []}   # one entry per dot
for book in load_books():
    chunks = load_chunks(book)
    vectors.append(load_vectors(book, chunks))
    author = book["author"].split(",")[0].split()[-1]   # "Chip Huyen" -> "Huyen"
    for chunk in chunks:
        info["book"].append(author)
        info["chapter"].append(chunk["chapter"])
        info["section"].append(chunk["section"] or "(chapter intro)")
        info["pages"].append(f"{chunk['first_page']}-{chunk['last_page']}")
        info["start"].append(chunk["text"][:80].replace("\n", " "))
vectors = np.vstack(vectors)   # all books in one table: 2,835 rows x 384 numbers

start = time.perf_counter()
tsne = TSNE(n_components=2, perplexity=PERPLEXITY, metric="cosine", init="pca", random_state=42)
points = tsne.fit_transform(vectors)   # 2,835 rows x 2 numbers
print(f"t-SNE: {vectors.shape} -> {points.shape} in {time.perf_counter() - start:.1f} s")

info["x"] = points[:, 0]
info["y"] = points[:, 1]
figure = px.scatter(info, x="x", y="y", color="book",
                    hover_data=["chapter", "section", "pages", "start"],
                    title=f"{len(vectors)} chunks, {EMBEDDING_MODEL}, t-SNE")

PLOTS_DIR.mkdir(parents=True, exist_ok=True)
path = PLOTS_DIR / f"{model_folder().name}_tsne.html"
figure.write_html(path, include_plotlyjs="cdn")
print(f"saved {path}")