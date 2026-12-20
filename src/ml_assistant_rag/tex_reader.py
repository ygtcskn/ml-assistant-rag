"""Read an arXiv source package as text, without running TeX or extracting files."""

import gzip
import io
import posixpath
import re
import tarfile
from pathlib import Path

from ml_assistant_rag.tex_cleaner import clean_sections

MAX_ARCHIVE = 128 * 1024 * 1024  # uncompressed, including figures
MAX_TEXT = 8 * 1024 * 1024
INCLUDE = re.compile(r'\\(?:input|include)\b\s*(?:\{([^{}]+)\}|([^\s{}%]+))')


def _name(path):
    """Keep every lookup in the virtual directory of regular archive members."""
    path = posixpath.normpath(path)
    if path.startswith(("/", "../")) or path == ".." or "\\" in path or ":" in path:
        raise ValueError(f"Unsafe TeX path: {path!r}")
    return path


def _read_sources(archive):
    with gzip.open(archive, "rb") as stream:
        data = stream.read(MAX_ARCHIVE + 1)
    if len(data) > MAX_ARCHIVE:
        raise ValueError("arXiv package too large")
    try:
        package = tarfile.open(fileobj=io.BytesIO(data), mode="r:")
    except tarfile.ReadError:
        # A single-file submission can be a gzipped .tex file.
        if len(data) > MAX_TEXT or b"\\begin{document}" not in data:
            raise ValueError("Expected a TeX file or a tar archive") from None
        return {"main.tex": data.decode("utf-8-sig", errors="replace")}

    sources = {}
    size = 0
    with package:
        for member in package:
            if not member.isfile() or not member.name.lower().endswith((".tex", ".ltx")):
                continue
            name = _name(member.name)
            size += member.size
            if size > MAX_TEXT or name in sources:
                raise ValueError(f"Too much or duplicate TeX content at {name}")
            with package.extractfile(member) as file:
                sources[name] = file.read().decode("utf-8-sig", errors="replace")
    return sources


def _document(sources):
    """Follow referenced files in order, ignoring unused templates and old versions."""
    files = {}
    for name, text in sources.items():
        text = re.sub(r"(?m)(?<!\\)((?:\\\\)*)%[^\n]*", r"\1", text)
        text = re.sub(r"\\begin\{comment\}.*?\\end\{comment\}|\\iffalse\b.*?\\fi\b", "", text, flags=re.S)
        files[name] = text.split(r"\end{document}", 1)[0]
    roots = [name for name, text in files.items() if r"\begin{document}" in text]
    if not roots:
        raise ValueError("No TeX document in source package")
    main = min(roots, key=lambda n: (n.count("/"), posixpath.basename(n) != "main.tex", n))
    root = posixpath.dirname(main)
    budget = MAX_TEXT
    includes = 0

    def expand(name, stack):
        nonlocal budget, includes
        if name in stack or len(stack) >= 32:
            raise ValueError(f"Cyclic or deeply nested TeX input: {name}")
        budget -= len(files[name])
        includes += 1
        if budget < 0 or includes > 2048:
            raise ValueError("Too many TeX inputs")

        def include(match):
            target = (match[1] or match[2]).strip().strip('"')
            # TikZ/PGF graphics do not contribute body text.
            if target.lower().endswith((".pgf", ".tikz", ".pdf", ".eps", ".bbl")):
                return ""
            for base in (root, posixpath.dirname(name)):
                path = _name(posixpath.join(base, target))
                for candidate in (path, path + ".tex"):
                    if candidate in files:
                        return "\n" + expand(candidate, stack + [name]) + "\n"
            raise ValueError(f"Missing input {target!r} in {name}")

        return INCLUDE.sub(include, files[name])

    return expand(main, [])


def read_sections(archive: Path) -> list[tuple[str, str]]:
    """Ordered (heading, text) pairs with paragraphs separated by blank lines."""
    return clean_sections(_document(_read_sources(archive)))
