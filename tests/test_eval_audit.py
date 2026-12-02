from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ovo_eval import audit, registry

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"


def _write(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def _minimal_root(base: Path) -> Path:
    root = base / "benchmarks"
    _write(root / "registry" / "capabilities.json", {
        "schema": "ovo.eval-capability-catalog/1",
        "capabilities": [{
            "capability_id": "ASK-C01", "product": "askovo",
            "service": "demand_validation", "name": "机会研究",
            "statement": "test", "owner": "askovo", "scenario_ids": ["A-S01"],
        }],
    })
    _write(root / "registry" / "scenarios.json", {
        "schema": "ovo.eval-scenario-catalog/1",
        "scenarios": [{
            "scenario_id": "A-S01", "product": "askovo", "title": "机会研究",
            "capability_ids": ["ASK-C01"], "case_refs": ["A-S01-CASE-901"],
            "implementation_status": "partial", "acceptance_status": "not_run",
            "entrypoints": ["askovo decide"], "existing_evidence": [],
            "test_refs": [], "missing": [],
        }],
    })
    _write(root / "registry" / "suites.json", {
        "schema": "ovo.eval-suite-catalog/1",
        "suites": [{
            "suite_id": "flagship", "kind": "flagship", "status": "ready",
            "purpose": "test", "case_ids": ["A-S01-CASE-901"],
        }],
    })
    shutil.copytree(BENCH / "rubrics", root / "rubrics")
    shutil.copytree(BENCH / "cases" / "A-S01-CASE-001",
                    root / "cases" / "A-S01-CASE-901")
    case_path = root / "cases" / "A-S01-CASE-901" / "case.json"
    doc = json.loads(case_path.read_text())
    doc["case_id"] = "A-S01-CASE-901"
    doc["input_class"] = "real_authorized"
    doc["visibility"] = "public"
    doc.pop("authorization_refs", None)
    doc.pop("consent_ref", None)
    case_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    return root


class AuditTest(unittest.TestCase):
    def test_real_authorized_without_consent_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = _minimal_root(Path(directory))
            result = audit.audit(root)
            codes = [item["code"] for item in result["errors"]]
            self.assertFalse(result["ok"])
            self.assertIn("REAL_AUTHORIZED_WITHOUT_CONSENT", codes)

    def test_private_case_must_not_be_public(self):
        with tempfile.TemporaryDirectory() as directory:
            root = _minimal_root(Path(directory))
            path = root / "cases" / "A-S01-CASE-901" / "case.json"
            doc = json.loads(path.read_text())
            doc["input_class"] = "private_case"
            doc["visibility"] = "public"
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
            result = audit.audit(root)
            self.assertIn("PRIVATE_CASE_PUBLIC",
                          [item["code"] for item in result["errors"]])

    def test_private_case_with_private_visibility_is_only_a_warning(self):
        with tempfile.TemporaryDirectory() as directory:
            root = _minimal_root(Path(directory))
            path = root / "cases" / "A-S01-CASE-901" / "case.json"
            doc = json.loads(path.read_text())
            doc["input_class"] = "private_case"
            doc["visibility"] = "private"
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
            result = audit.audit(root)
            self.assertTrue(result["ok"], result["errors"])
            self.assertIn("PRIVATE_IN_PUBLIC_TREE",
                          [item["code"] for item in result["warnings"]])

    def test_audit_is_structural_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = _minimal_root(Path(directory))
            result = audit.audit(root)
            self.assertEqual(result["schema"], "ovo.eval-asset-audit/1")
            self.assertIn("audit is not an evaluation result", result["boundary"])
            coverage = result["metrics"]["coverage"]
            self.assertEqual(1, coverage["scenarios_total"])
            self.assertEqual(1, coverage["capabilities_with_case"])


if __name__ == "__main__":
    unittest.main()
