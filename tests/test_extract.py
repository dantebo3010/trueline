"""Extraction has to work on what people actually keep, and fail loudly when it cannot."""
from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from trueline_gate import extract as ex  # noqa: E402


class ExtractTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="trueline-extract-"))

    def test_invalid_utf8_is_reported_instead_of_indexing_replacement_characters(self):
        for suffix in (".md", ".py", ".html", ".vtt"):
            with self.subTest(suffix=suffix):
                path = self.dir / ("note" + suffix)
                path.write_bytes("café".encode("latin-1"))
                self.assertEqual(ex.extract(path), ("", "encoding"))
        path = self.dir / "utf8.md"
        path.write_text("café", encoding="utf-8")
        self.assertEqual(ex.extract(path), ("café", "ok"))

    def test_html_drops_script_and_keeps_text(self) -> None:
        p = self.dir / "a.html"
        p.write_text("<html><body><h1>Runbook</h1><script>bad()</script>"
                     "<p>The cache ttl is 900 seconds.</p></body></html>")
        text, status = ex.extract(p)
        self.assertEqual(status, "ok")
        self.assertIn("900 seconds", text)
        self.assertNotIn("bad()", text)

    def test_docx_reads_paragraphs_without_a_dependency(self) -> None:
        p = self.dir / "b.docx"
        xml = ('<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
               'wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>The batch size is 500 records.'
               '</w:t></w:r></w:p><w:p><w:r><w:t>Second paragraph.</w:t></w:r></w:p></w:body></w:document>')
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("word/document.xml", xml)
        text, status = ex.extract(p)
        self.assertEqual(status, "ok")
        self.assertIn("500 records", text)
        self.assertIn("Second paragraph.", text)

    def test_pdf_without_the_optional_dependency_says_so(self) -> None:
        p = self.dir / "c.pdf"
        p.write_bytes(b"%PDF-1.4 not really a pdf")
        original = ex._pdf

        def missing(_path):
            raise ImportError("no pypdf")

        ex._pdf = missing
        try:
            text, status = ex.extract(p)
        finally:
            ex._pdf = original
        self.assertEqual(status, "missing:pypdf")
        self.assertEqual(text, "")

    def test_unsupported_file_is_reported_not_silently_skipped(self) -> None:
        p = self.dir / "d.xyz"
        p.write_text("hello")
        self.assertEqual(ex.extract(p), ("", "error:unsupported"))


if __name__ == "__main__":
    unittest.main()
