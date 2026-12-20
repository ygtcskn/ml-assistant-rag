import json
from functools import partial                                                     # NEW: to hand the download button a "read this PDF" function

import pymupdf                                                                   # NEW: to draw a paper's first page
import requests
import streamlit as st

from ml_assistant_rag.config import BOOKS_DIR, PAPERS_DIR, load_books, load_papers   # CHANGED: + books
from ml_assistant_rag.ui.chats import load_chats, new_chat_id, save_chat

API_URL = "http://127.0.0.1:8000"
SCOPE = "all"                                                                     # CHANGED: always search books and papers together
PANEL_HEIGHT = 620                                                                # NEW: pixels, the height of the three panels
SOURCES_WIDTH = 430                                                               # NEW: pixels, the Sources panel, just wider than a cover
COVER_HEIGHT = 380                                                                # NEW: pixels, an open paper's cover, so it fits the panel with its buttons
STRIP_COLORS = {                                                                  # NEW: Streamlit's own theme colors (page, gray, line)
    "dark": {"page": "#171614", "strip": "#2D2B27", "line": "#4A4742"},
    "light": {"page": "#FFFFFF", "strip": "#F0EFED", "line": "#D7D3CF"},
}
INPUT_ROOM = 120                                                                 # CHANGED: pixels under the messages for the question box + model menu

st.title("ML Assistant RAG")
st.caption("Ask questions about your books and research papers.")

if "chats" not in st.session_state:
    st.session_state.chats = load_chats()
if "chat_id" not in st.session_state:
    st.session_state.chat_id = new_chat_id()
chats = st.session_state.chats
messages = chats.setdefault(st.session_state.chat_id, [])


@st.cache_data
def get_models():
    """Ask the API once which models are allowed; Streamlit remembers the answer."""
    return requests.get(f"{API_URL}/models", timeout=10).json()


def answer_pieces(response, result):
    """Read the API's lines one by one: pass text pieces to the page, keep the rest in result."""
    for line in response.iter_lines():
        if not line:
            continue
        event = json.loads(line)
        if event["type"] == "text":
            yield event["text"]
        elif event["type"] == "sources":
            result["sources"] = event["sources"]
        elif event["type"] == "done":
            result["seconds"] = event["seconds"]


def show_sources(sources):
    """Link to the exact paper revision. Older saved book citations have no arXiv ID."""
    for source in sources:
        pages = source["pages"]
        location = f"{'pp.' if '-' in pages else 'p.'} {pages}"
        if arxiv_id := source.get("arxiv_id"):
            first_page = pages.split("-")[0]
            location = f"[PDF {location}](https://arxiv.org/pdf/{arxiv_id}#page={first_page})"
        st.markdown(f"**[{source['number']}]** {source['book']}, {location} — *{source['section']}*")


@st.cache_data
def get_papers():                                                                 # NEW
    """The papers listed in config/papers.toml, read once."""
    return load_papers()


@st.cache_data
def get_books():                                                                  # NEW
    """The books listed in config/books.toml, read once."""
    return load_books()


@st.cache_data
def first_page_png(path, height):                                                 # CHANGED: takes the full path (papers or books)
    """A PDF's first page as (PNG picture, width / height), or None if the PDF isn't there."""
    if not path.is_file():
        return None
    with pymupdf.open(path) as pdf:
        page = pdf[0]
        zoom = 2 * height / page.rect.height                                      # CHANGED: draw it 2x the shown size, sharp on any screen
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        return pixmap.tobytes("png"), pixmap.width / pixmap.height               # + the page's shape, to size it by height


def read_pdf(path):                                                               # NEW
    """The whole PDF as bytes, for the download button (only read when you click it)."""
    return path.read_bytes()


def open_only(key):                                                               # NEW
    """When a source opens, close every other source."""
    if st.session_state[key]:                                                     # this one was just opened
        for other in list(st.session_state):
            if other.startswith("open_") and other != key:
                st.session_state[other] = False


def show_kind(kind):                                                              # NEW
    """Switch the Sources list between papers and books."""
    st.session_state.source_kind = kind


def new_chat():
    """Open an empty chat; the old one stays in the list and on disk."""
    if st.session_state.chats[st.session_state.chat_id]:                         # an empty chat just stays open
        st.session_state.chat_id = new_chat_id()


def open_chat(chat_id):
    """Switch to a chat from the chat history."""
    st.session_state.chat_id = chat_id


try:
    models = get_models()
except requests.ConnectionError:
    st.error("The API isn't running. Start it first: uv run uvicorn ml_assistant_rag.api.api:app --port 8000")
    st.stop()


# NEW: the panels grow with the window (1080p, 1440p, 4K), the PANEL_HEIGHT numbers are only the starting point.
# Streamlit puts a box's height on a wrapper around it, so the rules size that wrapper.
# Stacked boxes get their height from flex-basis, side-by-side boxes (strip, list) from height.
st.html(f"""<style>
[data-testid="stMainBlockContainer"] {{ padding-top: 3rem; }}   /* the title closer to the top (Streamlit's default is 6rem) */
:root {{ --panel-height: max(450px, calc(100vh - 232px)); }}   /* the window, minus the title above; never under 450px */
[data-testid="stLayoutWrapper"]:has(> .st-key-sources_panel),
[data-testid="stLayoutWrapper"]:has(> .st-key-history_panel),
[data-testid="stLayoutWrapper"]:has(> .st-key-input_area) {{ flex-basis: var(--panel-height) !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chat_area) {{ flex-basis: calc(var(--panel-height) - {INPUT_ROOM}px) !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-source_strip),
[data-testid="stLayoutWrapper"]:has(> .st-key-source_list) {{ height: calc(var(--panel-height) - 34px) !important; }}
</style>""")

with st.container(border=True):                                                   # dark red, the main plate
    sources_col, chat_col, history_col = st.columns([26, 54, 20])                 # yellow | white | purple


with sources_col:                                                                 # yellow: the sources
    st.session_state.setdefault("source_kind", "papers")                          # NEW: papers show first
    kind = st.session_state.source_kind
    with st.container(border=True, height=PANEL_HEIGHT, width=SOURCES_WIDTH,  # CHANGED: fixed width, hugs the cover
                      horizontal=True, gap="small", key="sources_panel"):    # CHANGED: key, so the CSS below can size it
        with st.container(width=40, height=PANEL_HEIGHT - 34, border=False,      # the strip on the left (orange, blue), full height
                          gap=None, key="source_strip"):
            for name in ["papers", "books"]:
                st.button(name.capitalize(), key=f"kind_{name}", type="tertiary",  # CHANGED: plain, the CSS below draws them
                          width="stretch", on_click=show_kind, args=(name,))
            colors = STRIP_COLORS[st.context.theme.type or "dark"]                # NEW: follows the light / dark theme
            st.html(f"""<style>
                .st-key-source_strip {{                         /* gray, from the panel's top to its bottom, on its left edge */
                    background: {colors['strip']};
                    margin: -1rem 0 -1rem -1rem; border-radius: 0.5rem 0 0 0.5rem;
                    box-shadow: inset -1px 0 0 {colors['line']};   /* the right line, drawn under the tabs, so the selected one covers it */
                }}
                .st-key-source_strip button {{                  /* flat, no box */
                    border: none; border-radius: 0; background: transparent; padding: 0.75rem 0; opacity: 0.6;
                }}
                .st-key-source_strip button p {{               /* written vertically, read from bottom to top */
                    writing-mode: vertical-rl; transform: rotate(180deg);
                }}
                .st-key-kind_papers {{ border-bottom: 1px solid {colors['line']}; }}   /* the line between them */
                .st-key-kind_{kind} button {{ background: {colors['page']}; opacity: 1; }}   /* the selected one: page color */
            </style>""")

        with st.container(height=PANEL_HEIGHT - 34, border=False, key="source_list"):  # CHANGED: the list, scrolls on its own (fills the panel)
            st.markdown("**Source**")                                             # CHANGED: one title for both lists
            if kind == "papers":
                folder = PAPERS_DIR
                sources = [{**paper, "label": f"{paper['author']} {paper['year']} · {paper['title']}"}
                           for paper in get_papers()]
            else:                                                                 # NEW: books
                folder = BOOKS_DIR
                sources = [{**book, "label": f"{book['author'].split(',')[0]} · {book['title']}"}
                           for book in get_books()]

            st.session_state.setdefault(f"open_{sources[0]['file']}", True)       # the top one starts open
            for source in sources:                                                # each source opens in place, one at a time
                key = f"open_{source['file']}"
                path = folder / source["file"]
                with st.expander(source["label"], key=key, on_change=open_only, args=(key,)) as box:
                    if not box.open:                                              # closed: draw nothing inside, keeps the page fast
                        continue
                    picture = first_page_png(path, COVER_HEIGHT)
                    if picture is None:
                        st.caption(f"The PDF isn't in {folder.name}: {source['file']}")
                    else:
                        png, shape = picture
                        with st.container(horizontal_alignment="center"):         # centered
                            with st.container(width=int(COVER_HEIGHT * shape)):   # a box as wide as the cover at COVER_HEIGHT
                                st.image(png, width="stretch",                    # "stretch" so Streamlit doesn't shrink (blur) the picture
                                         alt=f"First page of {source['title']}")
                    if kind == "papers":                                          # CHANGED: books are copyrighted, so no buttons
                        with st.container(horizontal=True, horizontal_alignment="center"):  # the options at the bottom
                            st.download_button("Download", data=partial(read_pdf, path),
                                               file_name=source["file"], mime="application/pdf",
                                               icon=":material/download:", on_click="ignore",
                                               disabled=picture is None, key=f"download_{source['file']}")
                            st.link_button("arXiv", f"https://arxiv.org/abs/{source['arxiv_id']}",
                                           icon=":material/open_in_new:")


with history_col:                                                                 # NEW: purple, chat history (moved from the sidebar)
    with st.container(border=True, height=PANEL_HEIGHT, key="history_panel"):    # CHANGED: key, so the CSS above can size it
        st.markdown("**Chat history**")
        st.button("New chat", icon=":material/edit_square:", width="stretch", on_click=new_chat)
        with st.container(gap=None):
            for chat_id, chat in reversed(chats.items()):
                if not chat:                                                      # skip empty chats
                    continue
                title = chat[0]["content"][:48]                                   # CHANGED: no "Books ·" in front any more
                st.button(f"**{title}**" if chat_id == st.session_state.chat_id else title,
                          type="tertiary", wrap=False, key=f"chat_{chat_id}",
                          on_click=open_chat, args=(chat_id,))


chat_started = bool(messages) or bool(st.session_state.get("question"))          # NEW: a chat is open, or its first question was just sent

with chat_col:                                                                    # white, the chat
    if chat_started:                                                              # NEW: messages on top, question box at the bottom
        chat_area = st.container(height=PANEL_HEIGHT - INPUT_ROOM, border=False,  # messages scroll inside this box
                                 key="chat_area")
        input_area = st.container()
    else:                                                                         # NEW: empty chat, question box in the middle
        chat_area = None
        input_area = st.container(height=PANEL_HEIGHT, border=False, vertical_alignment="center",
                                  key="input_area")

    with input_area:
        _, input_col, _ = st.columns([0.2, 0.6, 0.2])                             # NEW: the question box takes the middle 60%
    with input_col:
        question = st.chat_input("Ask about your books and papers", key="question",   # CHANGED
                                 submit_mode="disable")
        with st.container(horizontal_alignment="right"):                          # NEW: model menu under the box, on the right
            model = st.selectbox("Model", models["models"], key="model",
                                 index=models["models"].index(models["default"]),
                                 label_visibility="collapsed", width=220)
            if model.startswith("claude"):
                st.caption("Anthropic receives your question, recent chat history and retrieved passages. API charges apply.")


if chat_area is not None:
    with chat_area:
        for message in messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message["role"] == "assistant":
                    st.caption(f"{message['model']} - {message['seconds']} s")
                    with st.expander("Sources"):
                        show_sources(message["sources"])


if question and chat_area is not None:
    history = [{"role": message["role"], "content": message["content"]}
               for message in messages]
    messages.append({"role": "user", "content": question, "scope": SCOPE})

    with chat_area:                                                               # NEW: draw the new messages in the white box
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            result = {"sources": [], "seconds": None}
            with st.spinner("Searching your books and papers..."):                # CHANGED
                response = requests.post(f"{API_URL}/ask/stream",
                                         json={"model": model, "question": question, "history": history, "scope": SCOPE},
                                         stream=True, timeout=300)
            if response.status_code != 200:
                if response.status_code == 503 and "application/json" in response.headers.get("Content-Type", ""):
                    st.error(response.json()["detail"])
                else:
                    st.error(f"The API returned {response.status_code}: {response.text}")
                messages.pop()                                                    # no answer, so forget the question too
                st.stop()

            answer = st.write_stream(answer_pieces(response, result))
            st.caption(f"{model} - {result['seconds']} s")
            with st.expander("Sources"):
                show_sources(result["sources"])

    messages.append({"role": "assistant", "content": answer,
                     "sources": result["sources"], "model": model,
                     "seconds": result["seconds"]})
    chats[st.session_state.chat_id] = chats.pop(st.session_state.chat_id)        # move this chat to the top of the list
    save_chat(st.session_state.chat_id, messages)
    st.rerun()
