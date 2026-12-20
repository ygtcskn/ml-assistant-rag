"""Index the paper catalog without processing any books."""
import argparse

from ml_assistant_rag.chunker import MAX_TOKENS, chunk_book, token_count, tokenizer
from ml_assistant_rag.config import EMBEDDING_MODEL, load_papers
from ml_assistant_rag.download_papers import source_path, verify_archive
from ml_assistant_rag.embedder import embed_chunks, load_vectors, save_vectors
from ml_assistant_rag.paper_pages import body_pages, locate, page_index
from ml_assistant_rag.processed_books import book_name, load_chunks, save_chunks
from ml_assistant_rag.search import load_model
from ml_assistant_rag.tex_reader import read_sections


def split_long(text):
    """Last resort for a single equation, table or sentence over the chunk budget."""
    while token_count(text) > MAX_TOKENS:
        offsets = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True,
                            verbose=False)["offset_mapping"]
        end = offsets[MAX_TOKENS - 3][1]
        space = max(text.rfind(" ", 0, end), text.rfind("\n", 0, end))
        if space > end // 2:
            end = space
        yield text[:end].rstrip()
        text = text[end:].lstrip()
    if text:
        yield text


def paper_chunks(paper):
    """Use TeX reading order, then ground each chunk against its own PDF revision."""
    archive = source_path(paper)
    verify_archive(archive.read_bytes(), paper)
    sections = read_sections(archive)
    headings = [(0, "chapter", paper["title"])]
    parts = []
    position = 0
    for name, body in sections:
        if not body.strip():
            continue
        name = name or paper["title"]
        headings.append((position, "section", name))
        part = name + "\n" + body.strip()
        parts.append(part)
        position += len(part) + 2
    text = "\n\n".join(parts)
    # TeX has no page breaks. Replace the temporary labels with PDF matches below.
    candidates = chunk_book(text, [(0, 0, "")], headings)
    pages = page_index(body_pages(paper))
    anchored = []
    for candidate in candidates:
        offset = 0
        for piece in split_long(candidate["text"]):
            first = candidate["text"].index(piece, offset)
            offset = first + len(piece)
            start = candidate["start"] + first
            chunk = dict(candidate, text=piece, start=start, end=start + len(piece),
                         words=len(piece.split()), tokens=token_count(piece),
                         source_type="paper", arxiv_id=paper["arxiv_id"])
            anchored.append((chunk, locate(piece, pages)))
    chunks = []
    for i, (chunk, match) in enumerate(anchored):
        # A display equation can have no text in common with the PDF. Only infer its
        # page when both adjacent passages in that section agree on the same page.
        if not match and 0 < i < len(anchored) - 1 and "$$" in chunk["text"]:
            before, left = anchored[i - 1]
            after, right = anchored[i + 1]
            if (left and right and left[1] == right[0]
                    and before["section"] == chunk["section"] == after["section"]):
                match = left[1], right[0]
                chunk["inferred_page"] = True
        if match:
            chunk["first_page"], chunk["last_page"] = match
            chunks.append(chunk)
    if not chunks or any(c["tokens"] > MAX_TOKENS for c in chunks):
        raise ValueError(f"{paper['file']}: invalid paper chunks")
    return chunks, len(anchored) - len(chunks)


def build(model_name=EMBEDDING_MODEL, *, process=True, embed=True):
    model = None
    total = skipped_total = 0
    for paper in load_papers():
        name = book_name(paper)
        if process:
            chunks, skipped = paper_chunks(paper)
            skipped_total += skipped
            save_chunks(paper, chunks)
            print(f"{name}: {len(chunks)} chunks, {skipped} without a PDF match excluded", flush=True)
        chunks = load_chunks(paper)
        total += len(chunks)
        if embed:
            try:
                vectors = load_vectors(paper, chunks, model_name)
            except (FileNotFoundError, ValueError):
                if model is None:
                    model = load_model(model_name)
                vectors = embed_chunks(model, chunks, batch_size=8)
                save_vectors(paper, chunks, vectors, model_name)
                print(f"{name}: embedded {len(vectors)} chunks", flush=True)
            if vectors.shape[0] != len(chunks):
                raise ValueError(f"{name}: incomplete vector index")
    print(f"{total} paper chunks in total")
    if process:
        print(f"{skipped_total} unaligned pieces excluded")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=EMBEDDING_MODEL)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--process-only", action="store_true")
    actions.add_argument("--embed-only", action="store_true")
    args = parser.parse_args()
    build(args.model, process=not args.embed_only, embed=not args.process_only)
