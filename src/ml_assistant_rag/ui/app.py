import json

import requests
import streamlit as st

from ml_assistant_rag.ui.chats import load_chats, new_chat_id, save_chat          # NEW

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="ML Assistant RAG")
st.title("ML Assistant RAG")
st.caption("This is a Streamlit app for ML Assistant RAG")

if "chats" not in st.session_state:                                               # CHANGED: all chats, read from disk once
    st.session_state.chats = load_chats()
if "chat_id" not in st.session_state:                                             # NEW: which chat is open
    st.session_state.chat_id = new_chat_id()
chats = st.session_state.chats                                                    # NEW: short names for the code below
messages = chats.setdefault(st.session_state.chat_id, [])                         # NEW: the open chat's messages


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


def new_chat():                                                                   # CHANGED: keeps the old chat
    """Open an empty chat; the old one stays in the list and on disk."""
    if st.session_state.chats[st.session_state.chat_id]:                         # an empty chat just stays open
        st.session_state.chat_id = new_chat_id()


def open_chat(chat_id):                                                           # NEW
    """Switch to a chat from the sidebar."""
    st.session_state.chat_id = chat_id


try:
    models = get_models()
except requests.ConnectionError:
    st.error("The API isn't running. Start it first: uv run uvicorn ml_assistant_rag.api.api:app --port 8000")
    st.stop()


with st.sidebar:
    model = st.selectbox("Model", models["models"],
                         index=models["models"].index(models["default"]))
    if model.startswith("claude"):
        st.caption("This model runs on Anthropic's servers: the 5 passages are sent over the internet.")
    st.button("New chat", icon=":material/edit_square:", width="stretch", on_click=new_chat)   # CHANGED: icon, full width

    st.caption("Recent chats")                                                    # NEW: the list, newest first
    with st.container(gap=None):
        for chat_id, chat in reversed(chats.items()):
            if not chat:                                                          # skip empty chats
                continue
            title = chat[0]["content"][:48]                                       # the chat's first question
            st.button(f"**{title}**" if chat_id == st.session_state.chat_id else title,
                      type="tertiary", wrap=False, key=f"chat_{chat_id}",
                      on_click=open_chat, args=(chat_id,))


for message in messages:                                                          # CHANGED: the open chat only
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant":
            st.caption(f"{message['model']} - {message['seconds']} s")
            show_sources(message["sources"])


question = st.chat_input("Ask about the books", submit_mode="disable")

if question:
    messages.append({"role": "user", "content": question})                       # CHANGED: messages
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        result = {"sources": [], "seconds": None}
        with st.spinner("Searching the books..."):
            response = requests.post(f"{API_URL}/ask/stream", json={"model": model, "question": question},
                                     stream=True, timeout=300)
        if response.status_code != 200:
            st.error(f"The API returned {response.status_code}: {response.text}")
            st.stop()

        answer = st.write_stream(answer_pieces(response, result))
        st.caption(f"{model} - {result['seconds']} s")
        show_sources(result["sources"])

    messages.append({"role": "assistant", "content": answer,                     # CHANGED: messages
                     "sources": result["sources"], "model": model,
                     "seconds": result["seconds"]})
    chats[st.session_state.chat_id] = chats.pop(st.session_state.chat_id)        # NEW: move this chat to the top of the list
    save_chat(st.session_state.chat_id, messages)                                 # NEW: write it to data/chats/
    st.rerun()                                                                    # NEW: draw again so the sidebar shows it