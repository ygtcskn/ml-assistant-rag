import hashlib
import unittest
from unittest.mock import patch

from ml_assistant_rag.config import load_books, load_papers
from ml_assistant_rag.download_papers import verify_archive
from ml_assistant_rag.paper_pages import body_pages, locate, page_index


class PageTests(unittest.TestCase):
    def test_paper_catalog_is_disjoint_from_books(self):
        names = [entry["file"].casefold() for entry in load_books() + load_papers()]
        self.assertEqual(len(names), len(set(names)))

    def test_revision_and_checksum(self):
        data = b"\x1f\x8btest"
        paper = {"arxiv_id": "1234.56789v1", "sha256": hashlib.sha256(data).hexdigest()}
        verify_archive(data, paper)
        with self.assertRaises(ValueError):
            verify_archive(data + b"bad", paper)

    def test_anchors_and_ambiguity(self):
        repeated = "This is a repeated running header"
        left = "There are six unique words here describing natural language"
        right = "Pretraining takes several days and uses distributed processing"
        index = page_index([(2, repeated + "\n" + left), (3, repeated + "\n" + right)])
        self.assertEqual(locate(left, index), ("2", "2"))
        self.assertEqual(locate(left + ". " + right, index), ("2", "3"))
        self.assertIsNone(locate(repeated, index))
        self.assertIsNone(locate("unseen text", index))

    def test_table_decimals(self):
        index = page_index([(7, "93.1 85.4 78.9 88.8 33.2")])
        self.assertEqual(locate("93.1 | 85.4 | 78.9 | 88.8 | 33.2", index), ("7", "7"))

    @patch("ml_assistant_rag.paper_pages.pymupdf.open")
    def test_references_and_appendix_on_same_page(self, open_pdf):
        from unittest.mock import Mock
        p1, p2 = Mock(), Mock()
        p1.get_text.return_value = "arXiv:1234.56789v1\nAbstract"
        p2.get_text.return_value = "Conclusion\nReferences\nAn unrelated paper\nA\nMore details\nProof"
        open_pdf.return_value.__enter__.return_value = [p1, p2]
        paper = dict(file="sample.pdf", pages=2, arxiv_id="1234.56789v1",
                     references_page=2, resume_page=2, resume_at="A. More details")
        self.assertEqual(dict(body_pages(paper))[2], "Conclusion\nA\nMore details\nProof")
        with self.assertRaises(ValueError):
            list(body_pages(dict(paper, arxiv_id="1234.56789v2")))
        with self.assertRaises(ValueError):
            list(body_pages(dict(paper, resume_at="Unrelated heading")))
