import json

import requests
import streamlit as st

from ml_assistant_rag.ui.chats import load_chats, new_chat_id, save_chat

API_URL = "http://127.0.0.1:8000"
PANEL_HEIGHT = 620                                                                # NEW: pixels, the height of the three panels
INPUT_ROOM = 120                                                                  # CHANGED: pixels under the messages for the question box + model menu

st.set_page_config(page_title="ML Assistant RAG", layout="wide")                  # CHANGED: wide, so the plate can use the whole width
st.title("ML Assistant RAG")
st.caption("This is a Streamlit app for ML Assistant RAG")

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
    """The numbered sources, folded away under the answer."""
    with st.expander("Sources"):
        for source in sources:
            st.markdown(f"**[{source['number']}]** {source['book']}, pp. {source['pages']} - *{source['section']}*")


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


with st.sidebar:                                                                  # orange: empty for now (an empty sidebar disappears)
    st.caption("Pages (Chat, Papers) will go here.")                              # CHANGED: the model menu moved under the question box


with st.container(border=True):                                                   # NEW: dark red, the main plate
    sources_col, chat_col, history_col = st.columns([26, 54, 20])                 # NEW: yellow | white | purple


with sources_col:                                                                 # NEW: yellow, books and papers (empty for now)
    with st.container(border=True, height=PANEL_HEIGHT):
        st.markdown("**Sources**")
        with st.container(border=True, height=300):                               # big blue box: the chosen source's first page
            st.caption("The first page of the source you click will show here.")
        for number in range(1, 4):                                                # thin blue boxes: the sources
            with st.container(border=True):
                st.caption(f"Source {number}")


with history_col:                                                                 # NEW: purple, chat history (moved from the sidebar)
    with st.container(border=True, height=PANEL_HEIGHT):
        st.markdown("**Chat history**")
        st.button("New chat", icon=":material/edit_square:", width="stretch", on_click=new_chat)
        with st.container(gap=None):
            for chat_id, chat in reversed(chats.items()):
                if not chat:                                                      # skip empty chats
                    continue
                title = chat[0]["content"][:48]                                   # the chat's first question
                st.button(f"**{title}**" if chat_id == st.session_state.chat_id else title,
                          type="tertiary", wrap=False, key=f"chat_{chat_id}",
                          on_click=open_chat, args=(chat_id,))


chat_started = bool(messages) or bool(st.session_state.get("question"))          # NEW: a chat is open, or its first question was just sent

with chat_col:                                                                    # white, the chat
    if chat_started:                                                              # NEW: messages on top, question box at the bottom
        chat_area = st.container(height=PANEL_HEIGHT - INPUT_ROOM, border=False) # messages scroll inside this box
        input_area = st.container()
    else:                                                                         # NEW: empty chat, question box in the middle
        chat_area = None
        input_area = st.container(height=PANEL_HEIGHT, border=False, vertical_alignment="center")

    with input_area:
        _, input_col, _ = st.columns([0.2, 0.6, 0.2])                             # NEW: the question box takes the middle 60%
    with input_col:
        question = st.chat_input("Ask about the books", key="question",          # CHANGED: key, so the page knows a question was just sent
                                 submit_mode="disable")
        with st.container(horizontal_alignment="right"):                          # NEW: model menu under the box, on the right
            model = st.selectbox("Model", models["models"], key="model",
                                 index=models["models"].index(models["default"]),
                                 label_visibility="collapsed", width=220)
            if model.startswith("claude"):
                st.caption("This model runs on Anthropic's servers: the 5 passages are sent over the internet.")


if chat_started:                                                                  # CHANGED: only when there's a chat to show
    with chat_area:
        for message in messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message["role"] == "assistant":
                    st.caption(f"{message['model']} - {message['seconds']} s")
                    show_sources(message["sources"])


if question:
    history = [{"role": message["role"], "content": message["content"]}
               for message in messages]
    messages.append({"role": "user", "content": question})

    with chat_area:                                                               # NEW: draw the new messages in the white box
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            result = {"sources": [], "seconds": None}
            with st.spinner("Searching the books..."):
                response = requests.post(f"{API_URL}/ask/stream",
                                         json={"model": model, "question": question, "history": history},
                                         stream=True, timeout=300)
            if response.status_code != 200:
                st.error(f"The API returned {response.status_code}: {response.text}")
                messages.pop()                                                    # no answer, so forget the question too
                st.stop()

            answer = st.write_stream(answer_pieces(response, result))
            st.caption(f"{model} - {result['seconds']} s")
            show_sources(result["sources"])

    messages.append({"role": "assistant", "content": answer,
                     "sources": result["sources"], "model": model,
                     "seconds": result["seconds"]})
    chats[st.session_state.chat_id] = chats.pop(st.session_state.chat_id)        # move this chat to the top of the list
    save_chat(st.session_state.chat_id, messages)
    st.rerun()
