import json                                                                       # NEW

import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="ML Assistant RAG")
st.title("ML Assistant RAG")
st.caption("This is a Streamlit app for ML Assistant RAG")


@st.cache_data
def get_models():
    """Ask the API once which models are allowed; Streamlit remembers the answer."""
    return requests.get(f"{API_URL}/models", timeout=10).json()


def answer_pieces(response, result):                                              # NEW (improvement 3)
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


try:
    models = get_models()
except requests.ConnectionError:
    st.error("The API isn't running. Start it first: uv run uvicorn ml_assistant_rag.api.api:app --port 8000")  # CHANGED: api.api
    st.stop()


model = st.selectbox("Model", models["models"],
                     index=models["models"].index(models["default"]))
if model.startswith("claude"):
    st.caption("This model runs on Anthropic's servers: the 5 passages are sent over the internet.")


with st.form("ask_form"):
    question = st.text_input("Your question", placeholder="How does batch normalization work?")
    asked = st.form_submit_button("Ask")

if asked and not question:
    st.warning("Type a question first. The grey text is only an example.")

if asked and question:
    result = {"sources": [], "seconds": None}                                     # NEW: filled while the answer streams
    with st.spinner("Searching the books..."):                                    # CHANGED: now only covers the search
        response = requests.post(f"{API_URL}/ask/stream", json={"model": model, "question": question},   # CHANGED
                                 stream=True, timeout=300)
    if response.status_code != 200:
        st.error(f"The API returned {response.status_code}: {response.text}")
        st.stop()

    st.write_stream(answer_pieces(response, result))                              # CHANGED: was st.markdown(result["answer"])
    st.caption(f"{model} - {result['seconds']} s")

    st.subheader("Sources")
    for source in result["sources"]:
        st.markdown(f"**[{source['number']}]** {source['book']}, pp. {source['pages']} - *{source['section']}*")