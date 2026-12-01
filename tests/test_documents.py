#!/usr/bin/env python3
"""S-03: one document parsing contract, with explicit backend refusal."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ovo_content import documents


class DocumentIntelligenceTest(unittest.TestCase):
    def test_text_and_html_share_one_contract(self):
        text = documents.parse_text("第一行\n第二行", source="memo.txt", title="memo")
        self.assertEqual("ovo.document/1", text["schema"])
        self.assertEqual("text", text["backend"])
        self.assertIn("第一行", text["text"])

        html = (
            "<html><head><title>报告</title></head><body>"
            "<script>ignore()</script><p>正文一</p>"
            "<table><tr><th>项目</th><th>金额</th></tr>"
            "<tr><td>A</td><td>10</td></tr></table></body></html>"
        )
        parsed = documents.parse_html(html, source="report.html")
        self.assertEqual("报告", parsed["title"])
        self.assertIn("正文一", parsed["text"])
        self.assertNotIn("ignore", parsed["text"])
        self.assertEqual([["项目", "金额"], ["A", "10"]], parsed["tables"][0])

    def test_csv_and_json_are_tabular_inputs(self):
        csv_doc = documents.parse_csv("name,amount\nA,10\nB,20\n", source="bills.csv")
        self.assertEqual("csv", csv_doc["backend"])
        self.assertEqual([["name", "amount"], ["A", "10"], ["B", "20"]],
                         csv_doc["tables"][0])
        json_doc = documents.parse_json('{"a": 1}', source="x.json")
        self.assertEqual("json", json_doc["backend"])
        self.assertIn('"a": 1', json_doc["text"])

    def test_installed_markitdown_backend_is_actually_called(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.docx"
            path.write_bytes(b"PK\\x03\\x04")
            expected = documents.parse_text("converted", source=path)
            expected["backend"] = "markitdown"
            with mock.patch.object(documents, "available_backends", return_value=["markitdown"]), \
                 mock.patch.object(documents, "_parse_markitdown", return_value=expected, create=True) as run:
                got = documents.parse(path)
        self.assertEqual("converted", got["text"])
        run.assert_called_once_with(path)

    def test_binary_document_is_never_read_as_utf8_before_backend_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "large.pdf"
            path.write_bytes(b"%PDF-1.4")
            with mock.patch.object(documents, "available_backends", return_value=["docling"]), \
                 mock.patch.object(documents, "_parse_docling", return_value=documents.parse_text("pdf"), create=True), \
                 mock.patch.object(Path, "read_text", side_effect=AssertionError("binary read")):
                got = documents.parse(path)
        self.assertEqual("pdf", got["text"])

    def test_trafilatura_extracts_web_article_when_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "article.html"
            path.write_text("<html><body><nav>menu</nav><article>story</article></body></html>",
                            encoding="utf-8")
            expected = documents.parse_text("story", source=path)
            expected["backend"] = "trafilatura"
            with mock.patch.object(documents, "available_backends", return_value=["trafilatura"]), \
                 mock.patch.object(documents, "_parse_trafilatura", return_value=expected, create=True) as run:
                got = documents.parse(path)
        self.assertEqual("story", got["text"])
        run.assert_called_once()

    def test_parse_web_uses_shared_trafilatura_adapter(self):
        expected = documents.parse_text("main story", source="https://example.com/a")
        expected["backend"] = "trafilatura"
        with mock.patch.object(documents, "available_backends", return_value=["trafilatura"]), \
             mock.patch.object(documents, "_parse_trafilatura", return_value=expected) as run:
            got = documents.parse_web("<article>main story</article>", source="https://example.com/a")
        self.assertEqual("main story", got["text"])
        run.assert_called_once()

    def test_binary_document_refuses_with_backend_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.pdf"
            path.write_bytes(b"%PDF-1.4")
            with self.assertRaises(documents.DocumentError) as ctx:
                documents.parse(path)
        self.assertIn("markitdown", str(ctx.exception))
        self.assertIn("业务结论", documents.parse_text("x")["boundary"])


if __name__ == "__main__":
    unittest.main()
