#!/usr/bin/env python3
"""S-01: one acquisition record and the shared source-registry check."""
import json
import unittest
import io
from pathlib import Path

from ovo_content import acquisition

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "knowledge" / "research" / "registry.json"


class _Response(io.BytesIO):
    def __init__(self, body, content_type="text/html; charset=utf-8"):
        super().__init__(body)
        self.headers = {"Content-Type": content_type}
        self.url = "https://example.com/final"

    def geturl(self):
        return self.url


class AcquisitionContractTest(unittest.TestCase):
    def test_web_fetch_executes_and_returns_a_provenance_record(self):
        response = _Response(b"<html><body><p>Hello</p></body></html>")
        got = acquisition.fetch_web(
            "https://example.com/start", access_basis="public_web",
            opener=lambda request, timeout: response,
            fetched_at="2026-12-01T00:00:00+00:00")
        self.assertEqual("Hello", got["content"])
        self.assertEqual("https://example.com/final", got["url"])
        self.assertEqual("public_web", got["access_basis"])
        self.assertEqual("trafilatura" if got["metadata"].get("backend") == "trafilatura" else "html",
                         got["metadata"]["backend"])

    def test_rss_fetch_executes_and_parses_real_feed_items(self):
        body = (b"<?xml version='1.0'?><rss><channel><title>Feed</title>"
                b"<item><title>One</title><link>https://example.com/1</link>"
                b"<description>Summary</description><pubDate>Mon, 01 Dec 2026 00:00:00 GMT</pubDate>"
                b"</item></channel></rss>")
        got = acquisition.fetch_rss(
            "https://example.com/feed.xml", access_basis="public_feed",
            opener=lambda request, timeout: _Response(body, "application/rss+xml"),
            fetched_at="2026-12-01T00:00:00+00:00")
        self.assertEqual("ovo.acquisition-record/1", got["schema"])
        self.assertEqual("Feed", got["metadata"]["title"])
        self.assertEqual("One", got["metadata"]["items"][0]["title"])
        self.assertEqual("https://example.com/1", got["metadata"]["items"][0]["url"])

    def test_json_fetch_executes_the_same_bounded_http_primitive(self):
        response = _Response(b'{"ok": true, "zero": 0}', "application/json")
        got = acquisition.fetch_json(
            "https://example.com/api", access_basis="registered_api",
            opener=lambda request, timeout: response, fetched_at="2026-12-01T00:00:00Z")
        self.assertEqual({"ok": True, "zero": 0}, got["metadata"]["value"])
        self.assertEqual("json-http", got["adapter"])

    def test_feed_projection_keeps_author_and_categories(self):
        feed = acquisition.parse_feed("""<rss><channel><title>F</title><item>
        <title>T</title><link>https://example.com/t</link><author>A</author>
        <category>AI</category></item></channel></rss>""")
        self.assertEqual("A", feed["items"][0]["author"])
        self.assertEqual(["AI"], feed["items"][0]["categories"])

    def test_fetch_rejects_non_http_and_missing_access_basis(self):
        with self.assertRaises(ValueError):
            acquisition.fetch_web("file:///tmp/private", access_basis="local")
        with self.assertRaises(ValueError):
            acquisition.fetch_rss("https://example.com/feed", access_basis="")

    def test_record_requires_access_basis_and_hashes_content(self):
        row = acquisition.record(
            adapter="reddit-json", source="reddit", url="https://reddit.com/r/x/1",
            fetched_at="2026-12-01T00:00:00Z", content="hello",
            access_basis="official_api")
        self.assertEqual("ovo.acquisition-record/1", row["schema"])
        self.assertTrue(row["content_hash"].startswith("sha256:"))
        self.assertEqual("official_api", row["access_basis"])
        with self.assertRaises(ValueError):
            acquisition.record(adapter="a", source="b", url="c", fetched_at="d",
                               content="e", access_basis="")

    def test_real_registry_validates_and_blocked_stays_disabled(self):
        document = json.loads(REGISTRY.read_text(encoding="utf-8"))
        got = acquisition.validate_registry(document)
        self.assertEqual(35, got["sources"])
        self.assertGreaterEqual(got["blocked"], 1)
        blocked = next(row for row in document["sources"] if row["status"] == "blocked")
        blocked["enabled"] = True
        with self.assertRaises(ValueError):
            acquisition.validate_registry(document)

    def test_duplicate_or_incomplete_sources_are_refused(self):
        with self.assertRaises(ValueError):
            acquisition.validate_registry({"sources": [
                {"source_id": "a", "status": "supported", "access_modes": ["api"],
                 "product_refs": ["askovo"]},
                {"source_id": "a", "status": "supported", "access_modes": ["api"],
                 "product_refs": ["askovo"]},
            ]})
        with self.assertRaises(ValueError):
            acquisition.validate_registry({"sources": [
                {"source_id": "b", "status": "supported", "access_modes": [],
                 "product_refs": ["askovo"]},
            ]})


if __name__ == "__main__":
    unittest.main()
