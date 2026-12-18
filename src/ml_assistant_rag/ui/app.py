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


try:
    models = get_models()
except requests.ConnectionError:
    st.error("The API isn't running. Start it first: uv run uvicorn ml_assistant_rag.api:app --port 8000")
    st.stop()


model = st.selectbox("Model", models["models"],
                     index=models["models"].index(models["default"]))
if model.startswith("claude"):
    st.caption("This model runs on Anthropic's servers: the 5 passages are sent over the internet.")


with st.form("ask_form"):                                                        # NEW: box + button send together
    question = st.text_input("Your question", placeholder="How does batch normalization work?")
    asked = st.form_submit_button("Ask")                                         # NEW: the form's own button

if asked and not question:                                                       # NEW: tell the user instead of doing nothing
    st.warning("Type a question first. The grey text is only an example.")

if asked and question:                                                           # CHANGED: was st.button("Ask") and question
    with st.spinner("Searching the books and writing the answer..."):
        response = requests.post(f"{API_URL}/ask", json={"model": model, "question": question}, timeout=300)
        if response.status_code != 200:
            st.error(f"The API returned {response.status_code}: {response.text}")
            st.stop()

        result = response.json()
        st.markdown(result["answer"])
        st.caption(f"{result['model']} - {result['seconds']} s")

        st.subheader("Sources")
        for source in result["sources"]:
            st.markdown(f"**[{source['number']}]** {source['book']}, pp. {source['pages']} - *{source['section']}*")