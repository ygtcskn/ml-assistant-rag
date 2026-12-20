import streamlit as st

from ml_assistant_rag.ui.markdown_page import anchor, has_page, section_titles

st.set_page_config(page_title="ML Assistant RAG", layout="wide")                  # only here, it applies to every page

MENU = {                                                                          # the menu in the left sidebar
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
}
page = st.navigation(MENU, position="hidden")    # CHANGED: we draw the menu ourselves, so it can show section titles

# The open page shows its section titles under it; a click jumps to that section.
st.html("""<style>
.st-key-menu .st-key-sections a { display: block; text-decoration: none; color: inherit; opacity: 0.7;
                                  font-size: 0.85rem; line-height: 1.5; padding: 0.1rem 0; }
.st-key-menu .st-key-sections a:hover { opacity: 1; }
.st-key-menu .st-key-sections .sub { padding-left: 0.9rem; }
.st-key-sections { margin: -0.4rem 0 0.4rem; padding-left: 2.4rem; box-sizing: border-box; }
</style>""")

with st.sidebar.container(key="menu"):
    for group, pages in MENU.items():
        st.caption(group)
        for item in pages:
            st.page_link(item, width="stretch")
            if item.url_path == page.url_path and has_page(item.url_path):          # the open page
                links = "".join(f'<a class="{"sub" if level == 3 else ""}" href="#{anchor(title)}">{title}</a>'
                                for level, title in section_titles(item.url_path))
                with st.container(key="sections"):
                    st.markdown(links, unsafe_allow_html=True)

page.run()                                                                        # draw the page that was clicked
