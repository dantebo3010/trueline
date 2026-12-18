"""Text out of the files people actually have, not only markdown.

Offline, and honest about what it cannot do. PDF needs pypdf; docx is read with the
standard library because a .docx is a zip of XML; HTML is parsed with html.parser.
When a dependency is missing the file is skipped with a reason the caller can print,
never silently and never as a traceback.
"""
from __future__ import annotations

import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".text", ".rst"}
HTML_SUFFIXES = {".html", ".htm"}
SUFFIXES = TEXT_SUFFIXES | HTML_SUFFIXES | {".pdf", ".docx"}


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self._skip += 1
        elif tag in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "section"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def _html(text: str) -> str:
    p = _Text()
    p.feed(text)
    return re.sub(r"\n{3,}", "\n\n", "".join(p.parts)).strip()


def _docx(path: Path) -> str:
    """A .docx is a zip. Paragraphs are w:p, their text runs are w:t."""
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml")
    root = ElementTree.fromstring(xml)
    out = []
    for para in root.iter(f"{ns}p"):
        line = "".join(t.text or "" for t in para.iter(f"{ns}t")).strip()
        if line:
            out.append(line)
    return "\n".join(out)


def _pdf(path: Path) -> str:
    from pypdf import PdfReader  # optional dependency, imported here so the rest works without it
    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception as exc:  # a broken page should not lose the document
            pages.append("")
    return "\n".join(pages).strip()


def extract(path: Path) -> tuple[str, str]:
    """Return (text, status). Status is "ok", "missing:pypdf", "empty" or "error:<what>"."""
    suffix = path.suffix.lower()
    try:
        if suffix in TEXT_SUFFIXES:
            return path.read_text(encoding="utf-8", errors="replace"), "ok"
        if suffix in HTML_SUFFIXES:
            text = _html(path.read_text(encoding="utf-8", errors="replace"))
            return text, "ok" if text else "empty"
        if suffix == ".docx":
            text = _docx(path)
            return text, "ok" if text else "empty"
        if suffix == ".pdf":
            try:
                text = _pdf(path)
            except ImportError:
                return "", "missing:pypdf"
            return text, "ok" if text else "empty"
    except Exception as exc:
        return "", f"error:{type(exc).__name__}"
    return "", "error:unsupported"
