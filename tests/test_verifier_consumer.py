#!/usr/bin/env python3
"""C-04: the shared Python verifier and the Rust consumer agree on bundles."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from ovo_acceptance import model

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "examples" / "valid-bundle.json"


def rust_binary():
    for name in ("debug", "release"):
        path = ROOT / "verifier-rs" / "target" / name / "ovo-verify"
        if path.is_file():
            return path
    return None


class VerifierConsumerTest(unittest.TestCase):
    def setUp(self):
        self.rust = rust_binary()
        if self.rust is None:
            self.skipTest("ovo-verify is not built; run cargo build in verifier-rs")

    def run_rust(self, path):
        proc = subprocess.run([str(self.rust), "bundle", str(path), "--json"],
                              capture_output=True, text=True, timeout=60)
        payload = json.loads(proc.stdout) if proc.stdout.strip() else {}
        return proc.returncode, payload

    def test_python_and_rust_agree_on_a_valid_bundle(self):
        bundle = json.loads(BUNDLE.read_text(encoding="utf-8"))
        python = model.validate_bundle(bundle)
        code, rust = self.run_rust(BUNDLE)
        self.assertEqual(0, code)
        self.assertEqual(python["ok"], rust["ok"])
        self.assertEqual(python["verdict"], rust["verdict"])
        self.assertEqual(python["contract_id"], rust["contract_id"])
        self.assertEqual(len(python["errors"]), len(rust["errors"]))

    def test_python_and_rust_reject_the_same_invalid_bundle(self):
        bundle = json.loads(BUNDLE.read_text(encoding="utf-8"))
        bundle["schema"] = "wrong/1"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bundle.json"
            path.write_text(json.dumps(bundle), encoding="utf-8")
            python = model.validate_bundle(bundle)
            code, rust = self.run_rust(path)
        self.assertFalse(python["ok"])
        self.assertFalse(rust["ok"])
        self.assertEqual(1, code)
        self.assertEqual(len(python["errors"]), len(rust["errors"]))
        self.assertEqual(python["errors"][0]["code"], rust["errors"][0]["code"])


if __name__ == "__main__":
    unittest.main()
