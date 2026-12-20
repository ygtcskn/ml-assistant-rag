"""Anchor TeX passages to the physical pages of the same PDF revision."""
from collections import Counter
import re
import unicodedata

import pymupdf

from ml_assistant_rag.config import PAPERS_DIR


def normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()


def compact(text):
    return "".join(c for c in normalize(text) if c.isalnum())


def body_pages(paper):
    """Exclude the bibliography, including when the appendix starts on its last page."""
    with pymupdf.open(PAPERS_DIR / paper["file"]) as doc:
        if len(doc) != paper["pages"] or f"arXiv:{paper['arxiv_id']}" not in doc[0].get_text():
            raise ValueError(f"{paper['file']}: PDF revision or page count differs from the catalog")
        refs, resume = paper["references_page"], paper.get("resume_page", len(doc) + 1)
        for number, page in enumerate(doc, 1):
            if refs < number < resume:
                continue
            lines = [line.strip() for line in page.get_text().splitlines() if line.strip()]
            keep = lines
            if number == refs:
                cut = next((i for i, line in enumerate(lines) if line.casefold() == "references"), None)
                if cut is None:
                    raise ValueError(f"{paper['file']}: missing References heading on page {refs}")
                keep, lines = lines[:cut], lines[cut + 1:]
            if number == resume:
                anchor = compact(paper["resume_at"])
                start = next((i for i in range(len(lines))
                              if compact(" ".join(lines[i:i + 5])).startswith(anchor)), None)
                if start is None:
                    raise ValueError(f"{paper['file']}: missing appendix heading on page {resume}")
                keep = (keep if refs == resume else []) + lines[start:]
            text = re.sub(r"(?<=\w)-\n(?=\w)", "", "\n".join(keep))
            if text.strip():
                yield number, text


def phrases(text):
    """Distinct four-word sequences. Ignore markup, punctuation and tiny numeric runs."""
    # Keep decimals together so a sequence of table scores can anchor a results row.
    words = re.findall(r"\d+\.\d+|[a-z0-9]+", normalize(text))
    return {p for p in zip(words, words[1:], words[2:], words[3:])
            if sum(map(len, p)) >= 12}


def page_index(pages):
    """Phrases repeated on multiple pages cannot identify a page."""
    index = {}
    for number, text in pages:
        for phrase in phrases(text):
            if phrase in index:
                index[phrase] = None
            else:
                index[phrase] = number
    return index


def locate(text, index):
    """Return a short contiguous page range, or None if there is no textual evidence."""
    counts = Counter(index[p] for p in phrases(text) if index.get(p))
    if not counts:
        return None
    best = max(counts, key=lambda n: (counts[n], -n))
    if counts[best] < 2:
        return None
    # Ignore incidental mentions on distant pages and weak matches to adjacent pages.
    left = best - 1 if counts[best - 1] >= 3 else best
    right = best + 1 if counts[best + 1] >= 3 else best
    return str(left), str(right)
