#!/usr/bin/env python3
"""Release smoke: execute each optional parser on a real local artifact."""
from __future__ import annotations

import json
import tempfile
import zipfile
from pathlib import Path

from ovo_content import documents


def make_docx(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as package:
        package.writestr("[Content_Types].xml", """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>""")
        package.writestr("_rels/.rels", """<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>""")
        package.writestr("word/document.xml", """<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Real DOCX body 42</w:t></w:r></w:p></w:body></w:document>""")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        docx = root / "report.docx"
        make_docx(docx)
        word = documents.parse(docx, backend="markitdown")
        assert "Real DOCX body 42" in word["text"]
        web = documents.parse_web("""<html><head><title>Real article</title></head><body><nav>navigation</nav><article><h1>Evidence</h1><p>This is a real article body with enough text to be extracted by the article parser.</p></article></body></html>""", source="article.html")
        assert "real article body" in web["text"]
        from reportlab.pdfgen import canvas
        pdf = root / "report.pdf"
        page = canvas.Canvas(str(pdf))
        page.drawString(72, 720, "Real PDF invoice 42 USD")
        page.save()
        parsed = documents.parse(pdf, backend="docling")
        assert "Real PDF invoice 42 USD" in parsed["text"]
        print(json.dumps({"markitdown": word["backend"], "trafilatura": web["backend"],
                          "docling": parsed["backend"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
