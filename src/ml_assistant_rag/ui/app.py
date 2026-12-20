import streamlit as st

st.set_page_config(page_title="ML Assistant RAG", layout="wide")                  # only here, it applies to every page

page = st.navigation({                                                            # the menu in the left sidebar
    "Assistant": [
        st.Page("app_pages/main.py", title="Main", icon=":material/chat:", default=True),
    ],
    "How it's built": [
        st.Page("app_pages/data_handling.py", title="Data handling", icon=":material/description:"),
        st.Page("app_pages/chunking.py", title="Chunking", icon=":material/content_cut:"),
        st.Page("app_pages/embedding.py", title="Embedding", icon=":material/scatter_plot:"),
        st.Page("app_pages/search.py", title="Search", icon=":material/search:"),
        st.Page("app_pages/generation.py", title="Generation", icon=":material/edit_note:"),
        st.Page("app_pages/retrieval_evaluation.py", title="Retrieval evaluation", icon=":material/fact_check:"),
        st.Page("app_pages/llm_as_judge.py", title="LLM as judge", icon=":material/gavel:"),
    ],
})
page.run()                                                                        # draw the page that was clicked
