import re

import streamlit as st

from ml_assistant_rag.config import PROJECT_ROOT

PAGES_DIR = PROJECT_ROOT / "docs" / "pages"

# The show/hide boxes are <details> in the Markdown, so GitHub shows them too.
# This style is only for the app (GitHub ignores it).
STYLE = """
<style>
[data-testid="stMarkdownContainer"] details {
    border: 1px solid rgba(128, 128, 128, 0.3);
    border-radius: 0.5rem;
    padding: 0 0.9rem;
    margin: 0 0 1rem;
}
[data-testid="stMarkdownContainer"] details > summary {
    cursor: pointer;
    padding: 0.55rem 0;
    font-size: 0.9rem;
    opacity: 0.75;
}
[data-testid="stMarkdownContainer"] details > summary:hover { opacity: 1; }
[data-testid="stMarkdownContainer"] details[open] > summary {
    border-bottom: 1px solid rgba(128, 128, 128, 0.2);
    margin-bottom: 0.75rem;
}
</style>
"""


def has_page(name):
    """Is there a docs/pages/<name>.md for this page?"""
    return (PAGES_DIR / f"{name}.md").exists()


def anchor(title):
    """The link target Streamlit gives a heading: 'Words broken at line ends' -> 'words-broken-at-line-ends'.
    Streamlit also splits capitals from digits and digits from letters: 'BM25' -> 'bm-25', '4B' -> '4-b'."""
    title = re.sub(r"([A-Z])(\d)", r"\1 \2", title)
    title = re.sub(r"(\d)([A-Za-z])", r"\1 \2", title)
    return "-".join(re.findall(r"[a-z0-9]+", title.lower()))


def section_titles(name):
    """The ## and ### titles of a page, in order: a list of (level, title). Code blocks are skipped."""
    titles = []
    fence = None   # the fence of the code block we're in, or None
    for line in (PAGES_DIR / f"{name}.md").read_text(encoding="utf-8").splitlines():
        ticks = re.match(r"`{3,}", line)
        if ticks and fence is None:
            fence = ticks.group()
        elif fence and line.strip() == fence:
            fence = None
        elif fence is None and line.startswith(("## ", "### ")):
            level, title = line.split(" ", 1)
            titles.append((len(level), title.strip()))
    return titles


def show_page(name):
    """Show docs/pages/<name>.md, the same text GitHub shows."""
    st.html(STYLE)
    text = (PAGES_DIR / f"{name}.md").read_text(encoding="utf-8")
    st.markdown(text, unsafe_allow_html=True)   # HTML needed for the <details> boxes
