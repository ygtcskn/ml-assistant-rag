"""Exercise source selection without a model, a running API or real saved chats."""
import json
import unittest
from unittest.mock import Mock, patch

import numpy as np
from streamlit.testing.v1 import AppTest

from ml_assistant_rag import search
from ml_assistant_rag.config import PROJECT_ROOT


class ScopeTests(unittest.TestCase):
    def test_scopes_select_aligned_rows_before_ranking(self):
        book = {"file": "textbook.pdf"}
        paper = {"file": "study.pdf", "arxiv_id": "1706.03762v7"}
        chunks = {"textbook.pdf": [{"book": "textbook"}],
                  "study.pdf": [{"book": "study", "source_type": "paper", "arxiv_id": paper["arxiv_id"]}]}
        vectors = {"textbook.pdf": np.array([[0., 1.]]), "study.pdf": np.array([[1., 0.]])}
        with (patch.object(search, "load_books", return_value=[book]),
              patch.object(search, "load_papers", return_value=[paper]) as catalog,
              patch.object(search, "load_chunks", side_effect=lambda doc: chunks[doc["file"]]),
              patch.object(search, "load_vectors", side_effect=lambda doc, *_: vectors[doc["file"]])):
            books, rows = search.load_index()
            catalog.assert_not_called()
            self.assertEqual(books, chunks["textbook.pdf"])
            np.testing.assert_array_equal(rows, vectors["textbook.pdf"])
            self.assertEqual(search.load_index(scope="papers")[0], chunks["study.pdf"])
            both, rows = search.load_index(scope="all")
            model = Mock()
            model.encode.return_value = np.array([[1., 0.]])
            best = search.dense_search("Which source?", model, both, rows, k=1)
            self.assertEqual(best[0][1]["book"], "study")
            paper["arxiv_id"] = "1706.03762v6"
            with self.assertRaises(ValueError):
                search.load_index(scope="papers")

    def test_chat_switches_preserve_scope_and_isolate_history(self):
        old_chat = [{"role": "user", "content": "Legacy book question"}]
        source = {"book": "Study", "pages": "3-4", "number": 1, "section": "Results",
                  "source_type": "paper", "arxiv_id": "1706.03762v7"}
        models = Mock()
        models.json.return_value = {"default": "local", "models": ["local"]}
        response = Mock(status_code=200)
        response.iter_lines.return_value = [
            json.dumps({"type": "sources", "sources": [source]}),
            json.dumps({"type": "text", "text": "Answer [1]."}),
            json.dumps({"type": "done", "seconds": 0.1}),
        ]
        with (patch("ml_assistant_rag.ui.chats.load_chats", return_value={"legacy": old_chat}),
              patch("ml_assistant_rag.ui.chats.save_chat") as saved,
              patch("requests.get", return_value=models),
              patch("requests.post", return_value=response) as post):
            app = AppTest.from_file(str(PROJECT_ROOT / "src/ml_assistant_rag/ui/app.py")).run()
            self.assertFalse(app.exception)
            app.button(key="chat_legacy").click().run()
            self.assertEqual(app.segmented_control[0].value, "books")
            app.segmented_control[0].set_value("papers").run()
            app.chat_input[0].set_value("What did the study find?").run()
            self.assertFalse(app.exception)
            self.assertEqual(post.call_args.kwargs["json"]["scope"], "papers")
            self.assertEqual(post.call_args.kwargs["json"]["history"], [])
            self.assertTrue(any("arxiv.org/pdf/1706.03762v7#page=3" in m.value for m in app.markdown))
            paper_chat_id = saved.call_args.args[0]
            app.segmented_control[0].set_value("all").run()
            self.assertFalse(app.chat_message)
            app.button(key=f"chat_{paper_chat_id}").click().run()
            self.assertEqual(app.segmented_control[0].value, "papers")
            app.button(key="chat_legacy").click().run()
            self.assertEqual(app.segmented_control[0].value, "books")
            self.assertFalse(app.exception)
