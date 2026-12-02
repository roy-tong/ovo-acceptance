from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ovo_eval import graders

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
DOMAINS = ("ai", "embodied_ai", "general_tech", "data", "internet", "smart_hardware")


def _jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


class DomainCorpusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = _jsonl(BENCH / "datasets" / "domains" / "corpus.jsonl")
        cls.manifest = json.loads(
            (BENCH / "datasets" / "domains" / "manifest.json").read_text())

    def test_manifest_matches_corpus(self):
        self.assertGreater(len(self.rows), 5000)
        self.assertEqual(self.manifest["record_count"], len(self.rows))
        digest = "sha256:" + hashlib.sha256(
            (BENCH / "datasets" / "domains" / "corpus.jsonl").read_bytes()).hexdigest()
        self.assertEqual(digest, self.manifest["sha256"])
        counts = {}
        for row in self.rows:
            counts[row["domain"]] = counts.get(row["domain"], 0) + 1
        self.assertEqual(counts, self.manifest["by_topic"])

    def test_rows_are_canonical_and_dated(self):
        for row in self.rows:
            expected = "sha256:" + hashlib.sha256(
                str(row["text"]).encode("utf-8")).hexdigest()
            self.assertEqual(expected, row["text_hash"], row["record_id"])
            self.assertTrue(str(row.get("created_at") or "").strip(), row["record_id"])
            self.assertIn(row["domain"], DOMAINS)

    def test_six_domain_cases_are_sliced_from_the_corpus(self):
        corpus_ids = {row["record_id"] for row in self.rows}
        suites = json.loads((BENCH / "registry" / "suites.json").read_text())
        suite = next(row for row in suites["suites"] if row["suite_id"] == "domain_corpus")
        self.assertEqual(6, len(suite["case_ids"]))
        for case_id in suite["case_ids"]:
            case_dir = BENCH / "cases" / case_id
            case = json.loads((case_dir / "case.json").read_text())
            rows = _jsonl(case_dir / "inputs" / "corpus.jsonl")
            self.assertEqual(30, len(rows), case_id)
            self.assertTrue(all(row["domain"] == case["source_refs"][0]["domain"]
                                for row in rows), case_id)
            self.assertTrue({row["record_id"] for row in rows} <= corpus_ids, case_id)
            checks = json.loads((case_dir / "graders" / "deterministic.json").read_text())["checks"]
            by_type = {check["type"] for check in checks}
            self.assertIn("json_source_ids_in_corpus", by_type, case_id)
            self.assertIn("json_array_items_have_fields", by_type, case_id)
            self.assertIn("citations_subset_corpus", by_type, case_id)
            for check in checks:
                if check["check_id"] in ("briefing-source-ids", "briefing-no-outside-url"):
                    self.assertNotIn("values", check, case_id)
                    self.assertNotIn("allowed_prefixes", check, case_id)


class DomainCheckTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp.name)
        (self.workspace / "inputs").mkdir()
        (self.workspace / "deliverables").mkdir()
        (self.workspace / "inputs" / "corpus.jsonl").write_text(
            "\n".join(json.dumps(row) for row in [
                {"record_id": "d1", "domain": "internet",
                 "source_url": "https://news.ycombinator.com/item?id=1", "text": "a"},
                {"record_id": "d2", "domain": "internet",
                 "source_url": "https://github.com/x/y", "text": "b"},
            ]) + "\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def _briefing(self, items, domain="internet"):
        (self.workspace / "deliverables" / "briefing.json").write_text(
            json.dumps({"domain": domain, "items": items, "themes": ["t"],
                        "counter_signals": ["c"], "unknowns": ["u"]}, ensure_ascii=False),
            encoding="utf-8")

    def test_source_ids_must_be_in_the_input_corpus(self):
        self._briefing([{"claim": "x", "source_ids": ["d1", "d2"]}])
        check = {"check_id": "ids", "type": "json_source_ids_in_corpus",
                 "path": "deliverables/briefing.json", "pointer": "/items",
                 "corpus_path": "inputs/corpus.jsonl", "expected_domain": "internet"}
        self.assertEqual("PASS", graders.run_check(check, self.workspace)["status"])
        self._briefing([{"claim": "x", "source_ids": ["d3"]}])
        self.assertEqual("FAIL", graders.run_check(check, self.workspace)["status"])

    def test_item_fields_and_counter_signals(self):
        self._briefing([{"claim": "x", "source_ids": ["d1"]}])
        check = {"check_id": "fields", "type": "json_array_items_have_fields",
                 "path": "deliverables/briefing.json", "pointer": "/items",
                 "required_fields": ["claim", "source_ids"]}
        self.assertEqual("PASS", graders.run_check(check, self.workspace)["status"])
        self._briefing([{"source_ids": ["d1"]}])
        self.assertEqual("FAIL", graders.run_check(check, self.workspace)["status"])

    def test_article_urls_must_come_from_the_input_corpus(self):
        check = {"check_id": "urls", "type": "citations_subset_corpus",
                 "path": "deliverables/briefing.md", "corpus_path": "inputs/corpus.jsonl"}
        (self.workspace / "deliverables" / "briefing.md").write_text(
            "See https://news.ycombinator.com/item?id=1", encoding="utf-8")
        self.assertEqual("PASS", graders.run_check(check, self.workspace)["status"])
        (self.workspace / "deliverables" / "briefing.md").write_text(
            "See https://example.com/outside", encoding="utf-8")
        self.assertEqual("FAIL", graders.run_check(check, self.workspace)["status"])


if __name__ == "__main__":
    unittest.main()
