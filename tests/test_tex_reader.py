import gzip
import io
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ml_assistant_rag.tex_reader import read_sections


class TexReaderTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.archive = Path(directory.name) / "submission.tar.gz"

    def package(self, files):
        with tarfile.open(self.archive, "w:gz") as archive:
            for name, text in files.items():
                member = tarfile.TarInfo(name)
                data = text.encode("utf-8")
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))

    def test_includes_in_order_and_appendix_after_references(self):
        self.package({
            "backup/main.tex": r"\begin{document}Old revision.\end{document}",
            "content/detail.tex": r"\subsection{Details}Details in another file.",
            "content/method.tex": r"\section{Our \textbf{method}\label{internal}}First.\input{detail}",
            "main.tex": r"""
                \documentclass{article}
                \newcommand{\model}{\textsc{Model-X}\xspace}
                \begin{document}
                \title{Article}
                \begin{abstract}\model reaches 90\% accuracy.\end{abstract}
                % \input{not-in-this-revision}
                \input{content/method}
                \bibliography{my-references}
                \begin{thebibliography}{1}\bibitem{key}A reference.\end{thebibliography}
                \appendix
                \include{appendix.tex}
                \end{document}
                \input{missing}
            """,
            "appendix.tex": r"\section*{Supplement}Extra notes.",
        })
        self.assertEqual(read_sections(self.archive), [
            ("Abstract", "Model-X reaches 90% accuracy."),
            ("Our method", "First."),
            ("Details", "Details in another file."),
            ("Supplement", "Extra notes."),
        ])
        self.assertEqual(list(self.archive.parent.iterdir()), [self.archive])

    def test_single_file_math_paragraphs_and_caption(self):
        source = r"""
            \newcommand{\vecx}[1]{\mathbf{#1}}
            \begin{document}
            \section[Short]{Long version}
            Use $\vecx{x}_i$ here~\citep[p. 2]{key}.

            \begin{equation}x=\frac{a}{b}\label{private}\end{equation}
            \begin{figure}\includegraphics[width=1in]{path.png}
            \caption[Short]{Mean \textit{test} score.}\end{figure}
            \end{document}
        """
        self.archive.write_bytes(gzip.compress(source.encode()))
        self.assertEqual(read_sections(self.archive), [
            ("Long version", "Use $\\mathbf{x}_i$ here.\n\n$$x=\\frac{a}{b}$$\n\nMean test score.")
        ])

    def test_rejects_bad_inputs(self):
        for target in ["../other.tex", "/external.tex", "missing", "self.tex"]:
            with self.subTest(target=target):
                self.package({"self.tex": r"\begin{document}\input{" + target + r"}\end{document}"})
                with self.assertRaises(ValueError):
                    read_sections(self.archive)

    def test_rejects_archive_traversal_and_excessive_size(self):
        self.package({"../bad.tex": r"\begin{document}Bad path."})
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            read_sections(self.archive)
        with patch("ml_assistant_rag.tex_reader.MAX_ARCHIVE", 10):
            with self.assertRaisesRegex(ValueError, "too large"):
                read_sections(self.archive)

    def test_no_tex_document(self):
        self.package({"not-a-paper.tex": r"\section{Orphaned content}"})
        with self.assertRaisesRegex(ValueError, "No TeX document"):
            read_sections(self.archive)
