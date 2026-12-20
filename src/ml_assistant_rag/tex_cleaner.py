"""Convert the body of a research paper to paragraphs, keeping math as TeX."""

import re
import unicodedata


def _argument(text, pos, opening="{", closing="}"):
    """Read one balanced argument. Escaped braces are part of the text."""
    i = pos
    while i < len(text) and text[i].isspace():
        i += 1
    if not text.startswith(opening, i):
        return None, pos
    start = i + 1
    depth = 1
    i += 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == opening:
            depth += 1
        elif text[i] == closing:
            depth -= 1
            if not depth:
                return text[start:i], i + 1
        i += 1
    return None, pos


DEFINITION = re.compile(
    r"\\(?:newcommand|renewcommand|providecommand|def)\*?\s*"
    r"\{?\\([A-Za-z]+)\}?\s*(?:\[(\d)\]|((?:#\d)+))?"
)
COMMAND = re.compile(r"\\([A-Za-z]+)")


def _expand_aliases(text):
    """Resolve short names and simple braced macro arguments in bounded passes."""
    aliases = {}
    pieces = []
    pos = 0
    for m in DEFINITION.finditer(text):
        if m.start() < pos:
            continue
        value, end = _argument(text, m.end())
        if value is None:
            continue
        name, arity, arguments = m.groups()
        n = int(arity or 0) or (arguments or "").count("#")
        if n <= 3 and len(value) < 400 and "##" not in value:
            aliases[name] = (n, value)
        pieces.append(text[pos:m.start()])
        pos = end
    text = "".join(pieces) + text[pos:]
    # Bound expansion even for cyclic or adversarial macro definitions.
    for _ in range(3):
        parts = []
        size = pos = 0
        for m in COMMAND.finditer(text):
            if m.start() >= pos and m[1] in aliases:
                n, value = aliases[m[1]]
                end = m.end()
                args = []
                for _ in range(n):
                    arg, end = _argument(text, end)
                    if arg is None:
                        break
                    args.append(arg)
                if len(args) != n:
                    continue
                size += len(value)
                for i, arg in enumerate(args, 1):
                    size += value.count(f"#{i}") * len(arg)
                if size > 4_000_000:
                    raise ValueError("Too much TeX macro expansion")
                if n:
                    value = re.sub(r"#([1-3])", lambda x: args[int(x[1]) - 1] if int(x[1]) <= n else "", value)
                parts.extend([text[pos:m.start()], value])
                pos = end
        if not parts:
            break
        text = "".join(parts) + text[pos:]
    return text


# Commands whose initial arguments describe presentation, internal IDs or references.
# With wrappers like \href{url}{title} the text argument remains in the stream.
DROP_ONE = set("""
    cite citet citep citealp citeauthor citeyear citealt citeyearpar newcite nocite
    label ref eqref autoref cref Cref pageref figref Figref secref Secref tabref
    includegraphics bibliographystyle bibliography index urlstyle color pagecolor
    href textcolor cellcolor rowcolor hspace vspace rotatebox scalebox raisebox
    cline cmidrule phantom vphantom hphantom colorbox pagestyle thispagestyle
    input include todo TODO fixme eat comt captionof captionsetup
    Xhline parbox pbox head pgfplotsset tag mathversion marginpar
""".split())
DROP_TWO = set("""
    setlength addtolength setcounter addtocounter rule multirow multicolumn
    resizebox fontsize tablestyle markboth
""".split())
DROP_ARGS = {**dict.fromkeys(DROP_ONE, 1), **dict.fromkeys(DROP_TWO, 2), "specialrule": 3, "makebox": 0}
ENV_ARGS = {"tabular": 1, "tabular*": 2, "tabularx": 2, "wrapfigure": 2, "wraptable": 2,
            "minipage": 1, "subfigure": 1, "subtable": 1, "adjustbox": 1, "adjustwidth": 2}
HEADINGS = {"section", "subsection", "subsubsection"}
MATH = re.compile(
    r"\\begin\{(equation\*?|align\*?|flalign\*?|multline\*?|gather\*?|eqnarray\*?)\}(.*?)\\end\{\1\}"
    r"|\\\[(.*?)\\\]|\$\$(.*?)\$\$|\\\((.*?)\\\)|(?<!\\)\$((?:\\.|[^\\$])*)\$",
    re.S,
)
MARKER = "\x1e"


def _structure(text):
    # Heading delimiters cannot appear in the source text.
    text = text.replace(MARKER, " ")
    text = re.sub(r"\\begin\{(thebibliography|tikzpicture|filecontents\*?)\}.*?\\end\{\1\}", "", text, flags=re.S)
    text = re.sub(r"\\(?:[hv]skip|kern|tabcolsep|itemsep|aboverulesep|belowrulesep)\s*=?\s*"
                  r"[-.\d]+\s*[a-z]+(?:\s+(?:plus|minus)\s+[-.\d]+[a-z]+)*", " ", text)
    text = re.sub(r"\\(?:cmidrule|cdashline)\([^)]*\)", r"\\cline", text)
    text = re.sub(r"\\ding\{(51|55|228)\}", lambda m: {"51": "✓", "55": "✗", "228": ""}[m[1]], text)
    pieces = []
    pos = 0
    for m in COMMAND.finditer(text):
        if m.start() < pos:
            continue
        cmd = m[1]
        end = m.end()
        if cmd in DROP_ARGS or cmd in HEADINGS or cmd == "caption":
            end += text.startswith("*", end)
            for _ in range(2):
                _, end = _argument(text, end, "[", "]")
        replacement = ""
        if cmd == "begin" or cmd == "end":
            env, end = _argument(text, end)
            if env is None or env.rstrip("*") in {"equation", "align", "flalign", "multline", "gather", "eqnarray",
                                                  "array", "cases", "aligned", "bmatrix", "matrix"}:
                continue
            if cmd == "begin":
                for _ in range(3 if env == "minipage" else 1):
                    _, end = _argument(text, end, "[", "]")
                for _ in range(ENV_ARGS.get(env, 0)):
                    _, end = _argument(text, end)
            replacement = "\n\n"
        elif cmd in HEADINGS:
            heading, end = _argument(text, end)
            if heading is None:
                continue
            replacement = MARKER + heading + MARKER
        elif cmd == "appendix":
            replacement = MARKER + "Appendix" + MARKER
        elif cmd in DROP_ARGS:
            count = DROP_ARGS[cmd]
            if cmd in {"setlength", "addtolength"}:
                key = re.compile(r"\s*\\[a-zA-Z]+").match(text, end)
                if key:
                    end = key.end()
                    count -= 1
            for _ in range(count):
                _, end = _argument(text, end)
            if cmd == "raisebox":
                for _ in range(2):
                    _, end = _argument(text, end, "[", "]")
        elif cmd == "newcolumntype":
            _, end = _argument(text, end)
            _, end = _argument(text, end, "[", "]")
            _, end = _argument(text, end)
        elif cmd in {"item", "par", "paragraph", "subparagraph", "caption", "parhead"}:
            replacement = "\n\n"
        else:
            continue
        pieces.extend([text[pos:m.start()], replacement])
        pos = end
    return "".join(pieces) + text[pos:]


WORDS = {"eg": "e.g.", "ie": "i.e.", "etal": "et al.", "etc": "etc.", "LaTeX": "LaTeX",
         "TeX": "TeX", "quad": " ", "qquad": " ", "S": "section ", "times": "×"}


def _plain(text):
    """Remove layout commands from prose only. Keep equations and their braces intact."""
    math = []

    def protect(m):
        expression = next(x for x in m.groups()[1:] if x is not None)
        delimiter = "$$" if m[1] or m[3] or m[4] else "$"
        math.append(delimiter + " ".join(expression.split()) + delimiter)
        return f"\x00{len(math)-1}\x00"

    text = MATH.sub(protect, text.replace("\x00", " "))
    text = re.sub(r"\\\\(?:\[[^\]\n]*\])?", "\n\n", text)
    text = re.sub(r"\\([A-Za-z]+)\*?", lambda m: WORDS.get(m[1], ""), text)
    text = re.sub(r"(?<!\\)&", " | ", text)
    text = re.sub(r"(?<!\\)[{}]", "", text)
    text = re.sub(r"\\([&%$_#{}])", r"\1", text)
    text = re.sub(r"\\[ ,;:!/]", " ", text)
    text = text.replace("~", " ").replace("''", '"').replace("``", '"')
    paragraphs = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        para = re.sub(r"(?i)\((?:see\s+)?(?:sec\.|fig\.|section|figure|table|appendix|eq\.)?\s*\)", "", para)
        para = re.sub(r" +([,.;:!?)])", r"\1", para)
        if any(c.isalnum() for c in para):
            paragraphs.append(re.sub(r"\x00(\d+)\x00", lambda m: math[int(m[1])], para))
    return "\n\n".join(paragraphs)


def clean_sections(text):
    """Return logical sections starting at the abstract, excluding references."""
    text = _expand_aliases(text)
    body = text.partition(r"\begin{document}")[2]
    if r"\begin{abstract}" in body:
        body = body.partition(r"\begin{abstract}")[2]
        first = "Abstract"
    else:
        first = "Introduction"
    parts = _structure(body).split(MARKER)
    sections = []
    for heading, content in zip([first] + parts[1::2], parts[::2]):
        heading = " ".join(_plain(_structure(heading)).split()) or first
        if heading.casefold() in {"references", "bibliography"}:
            continue
        content = _plain(content)
        if content:
            sections.append((heading, unicodedata.normalize("NFC", content)))
    if not sections:
        raise ValueError("No body text found in TeX document")
    return sections
