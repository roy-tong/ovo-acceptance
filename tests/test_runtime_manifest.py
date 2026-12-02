from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

from ovo_acceptance import model, runtime_manifest

ROOT = Path(__file__).resolve().parents[1]


class RuntimeModuleRecordTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def module_at(self, path: Path, name: str = "fixture.loaded") -> types.ModuleType:
        module = types.ModuleType(name)
        module.__file__ = str(path)
        return module

    def test_actual_module_object_path_and_full_byte_hash_are_recorded(self) -> None:
        source = self.root / "package" / "module.py"
        source.parent.mkdir()
        payload = b"# non-UTF8 fixture: \xff\nVALUE = 1\n"
        source.write_bytes(payload)
        module = self.module_at(source.parent / ".." / "package" / "module.py")

        record = runtime_manifest.module_record(module)

        self.assertEqual("fixture.loaded", record["module"])
        self.assertEqual(str(source.resolve()), record["path"])
        self.assertEqual("sha256:" + hashlib.sha256(payload).hexdigest(), record["source_sha256"])
        self.assertRegex(record["source_sha256"], r"^sha256:[0-9a-f]{64}$")
        self.assertNotIn("path", record["unknowns"])
        self.assertNotIn("source_sha256", record["unknowns"])

    def test_module_name_or_import_path_is_not_accepted_as_loaded_identity(self) -> None:
        with self.assertRaises(TypeError):
            runtime_manifest.module_record("ovo_acceptance.model")
        with self.assertRaises(TypeError):
            runtime_manifest.build(
                "askovo", "v2.29.0", ["ovo_acceptance.model"], "fixture-host")

    def test_artifact_path_supplies_identity_when_module_has_no_file(self) -> None:
        source = self.root / "loaded-artifact.py"
        source.write_bytes(b"VALUE = 'artifact'\n")
        module = types.ModuleType("fixture.artifact")

        record = runtime_manifest.module_record(module, artifact_path=source)

        self.assertEqual(str(source.resolve()), record["path"])
        self.assertEqual("sha256:" + hashlib.sha256(source.read_bytes()).hexdigest(),
                         record["source_sha256"])

    def test_installed_distribution_metadata_does_not_invent_git_identity(self) -> None:
        site = self.root / "site-packages"
        source = site / "fixture_distribution.py"
        source.parent.mkdir()
        source.write_text("VALUE = 42\n", encoding="utf-8")
        metadata = site / "fixture_dist-1.2.3.dist-info" / "METADATA"
        metadata.parent.mkdir()
        metadata.write_text(
            "Metadata-Version: 2.1\nName: fixture-dist\nVersion: 1.2.3\n",
            encoding="utf-8")
        (metadata.parent / "top_level.txt").write_text("fixture_distribution\n",
                                                        encoding="utf-8")
        (metadata.parent / "RECORD").write_text("fixture_distribution.py,,\n",
                                                  encoding="utf-8")
        sys.path.insert(0, str(site))
        self.addCleanup(lambda: sys.path.remove(str(site)))

        record = runtime_manifest.module_record(
            self.module_at(source, "fixture_distribution"), distribution="fixture-dist")

        self.assertEqual("fixture-dist", record["distribution"])
        self.assertEqual("1.2.3", record["distribution_version"])
        self.assertIsNone(record["source_commit"])
        self.assertIsNone(record["source_dirty"])
        self.assertIsNone(record["source_root"])
        self.assertEqual(["source_commit", "source_dirty", "source_root"], record["unknowns"])

    def test_build_infers_installed_distribution_from_top_level_metadata(self) -> None:
        site = self.root / "installed"
        source = site / "fixture_distribution.py"
        source.parent.mkdir()
        source.write_text("VALUE = 42\n", encoding="utf-8")
        metadata = site / "fixture_dist-1.2.3.dist-info" / "METADATA"
        metadata.parent.mkdir()
        metadata.write_text(
            "Metadata-Version: 2.1\nName: fixture-dist\nVersion: 1.2.3\n",
            encoding="utf-8")
        (metadata.parent / "top_level.txt").write_text("fixture_distribution\n",
                                                        encoding="utf-8")
        (metadata.parent / "RECORD").write_text("fixture_distribution.py,,\n",
                                                  encoding="utf-8")
        sys.path.insert(0, str(site))
        self.addCleanup(lambda: sys.path.remove(str(site)))

        document = runtime_manifest.build(
            "family", "test", [self.module_at(source, "fixture_distribution")], "host")

        self.assertEqual("fixture-dist", document["modules"][0]["distribution"])
        self.assertEqual("1.2.3", document["modules"][0]["distribution_version"])

    def test_source_checkout_never_binds_unrelated_installed_distribution(self) -> None:
        site = self.root / "unrelated-install"
        installed = site / "ovo_acceptance" / "model.py"
        installed.parent.mkdir(parents=True)
        installed.write_text("VALUE = 'installed'\n", encoding="utf-8")
        metadata = site / "ovo_lab-9.9.9.dist-info" / "METADATA"
        metadata.parent.mkdir()
        metadata.write_text(
            "Metadata-Version: 2.1\nName: ovo-lab\nVersion: 9.9.9\n", encoding="utf-8")
        (metadata.parent / "top_level.txt").write_text("ovo_acceptance\n", encoding="utf-8")
        (metadata.parent / "RECORD").write_text("ovo_acceptance/model.py,,\n", encoding="utf-8")
        sys.path.insert(0, str(site))
        self.addCleanup(lambda: sys.path.remove(str(site)))
        source_module = self.module_at(ROOT / "ovo_acceptance" / "model.py", "ovo_acceptance.model")

        for requested in ("ovo-lab", None):
            with self.subTest(requested=requested):
                record = runtime_manifest.module_record(source_module, distribution=requested)
                self.assertIsNone(record["distribution"])
                self.assertIsNone(record["distribution_version"])
                self.assertIn("distribution", record["unknowns"])
                self.assertIn("distribution_version", record["unknowns"])

    def test_missing_distribution_and_source_fields_stay_explicitly_unknown(self) -> None:
        module = types.ModuleType("fixture.without_file")

        record = runtime_manifest.module_record(module)

        for field in ("path", "source_sha256", "distribution", "distribution_version",
                      "source_commit", "source_dirty", "source_root"):
            self.assertIsNone(record[field], field)
        self.assertEqual(
            ["distribution", "distribution_version", "path", "source_commit",
             "source_dirty", "source_root", "source_sha256"],
            record["unknowns"])

    @unittest.skipUnless(shutil.which("git"), "git is required for source identity")
    def test_untracked_installed_module_inside_unrelated_repo_has_no_git_identity(self) -> None:
        unrelated = self.root / "unrelated-repo"
        subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", str(ROOT), str(unrelated)],
                       check=True)
        source = unrelated / "site-packages" / "installed.py"
        source.parent.mkdir()
        source.write_text("VALUE = 'installed'\n", encoding="utf-8")

        record = runtime_manifest.module_record(self.module_at(source, "installed"))

        self.assertIsNone(record["source_commit"])
        self.assertIsNone(record["source_dirty"])
        self.assertIsNone(record["source_root"])
        self.assertEqual(
            ["distribution", "distribution_version", "source_commit", "source_dirty", "source_root"],
            record["unknowns"])

    @unittest.skipUnless(shutil.which("git"), "git is required for source identity")
    def test_read_only_git_queries_distinguish_clean_and_dirty_source(self) -> None:
        clone = self.root / "clone"
        subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", str(ROOT), str(clone)],
                       check=True)
        source = clone / "ovo_acceptance" / "__init__.py"
        module = self.module_at(source, "ovo_acceptance")
        expected_commit = subprocess.run(
            ["git", "-C", str(clone), "rev-parse", "HEAD"],
            check=True, text=True, capture_output=True).stdout.strip()

        clean = runtime_manifest.module_record(module)
        self.assertEqual(expected_commit, clean["source_commit"])
        self.assertRegex(clean["source_commit"], r"^[0-9a-f]{40}$")
        self.assertFalse(clean["source_dirty"])
        self.assertEqual(str(clone.resolve()), clean["source_root"])

        source.write_text(source.read_text(encoding="utf-8") + "\n# dirty fixture\n",
                          encoding="utf-8")
        dirty = runtime_manifest.module_record(module)
        self.assertEqual(expected_commit, dirty["source_commit"])
        self.assertTrue(dirty["source_dirty"])
        self.assertFalse({"source_commit", "source_dirty", "source_root"} & set(dirty["unknowns"]))


class RuntimeManifestBuildTest(unittest.TestCase):
    def test_build_records_process_runtime_host_and_loaded_modules(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "loaded.py"
            source.write_text("VALUE = 1\n", encoding="utf-8")
            module = types.ModuleType("fixture.loaded")
            module.__file__ = str(source)

            document = runtime_manifest.build(
                "askovo", "v2.29.0", [module],
                {"name": "fixture-host", "model": "fixture-model", "session": "session-1"},
                capabilities={"skill": {"discovered": True}},
            )

        self.assertEqual("ovo.runtime-manifest/1", document["schema"])
        self.assertEqual("askovo", document["product"])
        self.assertEqual("v2.29.0", document["release"])
        self.assertEqual(os.getpid(), document["process"]["pid"])
        self.assertEqual(str(Path(sys.executable).resolve()), document["process"]["executable"])
        self.assertEqual(sys.version.split()[0], document["runtime"]["python_version"])
        self.assertEqual(sys.platform, document["runtime"]["platform"])
        self.assertEqual("fixture-host", document["host"]["name"])
        self.assertEqual("fixture-model", document["host"]["model"])
        self.assertEqual("fixture.loaded", document["modules"][0]["module"])
        self.assertEqual({"skill": {"discovered": True}}, document["capabilities"])

    def test_discovered_skill_never_becomes_host_loaded_skill(self) -> None:
        document = runtime_manifest.build(
            "folovo", "v0.11.1", [],
            {"name": "fixture-host", "skill_discovered": True},
            capabilities={"skill": {"declared": True, "available": True}},
        )

        self.assertTrue(document["host"]["skill_discovered"])
        self.assertIsNone(document["host"]["skill_loaded"])
        self.assertIn("skill_loaded", document["host"]["unknowns"])
        self.assertNotEqual(True, document["host"]["skill_loaded"])

    def test_empty_host_identity_is_unknown_not_empty_success(self) -> None:
        document = runtime_manifest.build("family", "unknown", [], "")

        self.assertIsNone(document["host"]["name"])
        self.assertIn("name", document["host"]["unknowns"])
        self.assertIsNone(document["host"]["skill_loaded"])

    def test_manifest_satisfies_registered_json_schema(self) -> None:
        document = runtime_manifest.build("family", "test", [], "fixture-host")
        schema = json.loads(
            (ROOT / "contracts" / "runtime-manifest.schema.json").read_text(encoding="utf-8"))

        self.assertEqual([], model.validate_instance(document, schema))


class RuntimeManifestSchemaTest(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(
            (ROOT / "contracts" / "runtime-manifest.schema.json").read_text(encoding="utf-8"))

    def module_record(self):
        return {
            "module": "fixture.loaded",
            "path": "/installed/fixture/loaded.py",
            "source_sha256": "sha256:" + "a" * 64,
            "distribution": "fixture-dist",
            "distribution_version": "1.2.3",
            "source_commit": "c" * 40,
            "source_dirty": False,
            "source_root": "/source",
            "unknowns": [],
        }

    def validate(self, record):
        document = runtime_manifest.build("family", "test", [], "fixture-host")
        document["modules"] = [record]
        return model.validate_instance(document, self.schema)

    def test_nullable_identity_fields_accept_consistent_known_and_unknown_records(self) -> None:
        self.assertEqual([], self.validate(self.module_record()))
        fields = ["path", "source_sha256", "distribution", "distribution_version",
                  "source_commit", "source_dirty", "source_root"]
        record = self.module_record()
        for field in fields:
            record[field] = None
        record["unknowns"] = sorted(fields)
        self.assertEqual([], self.validate(record))

    def test_identity_fields_reject_wrong_types(self) -> None:
        values = {
            "path": 1,
            "source_sha256": 1,
            "distribution": 1,
            "distribution_version": 1,
            "source_commit": 1,
            "source_dirty": "false",
            "source_root": 1,
        }
        for field, value in values.items():
            with self.subTest(field=field):
                record = self.module_record()
                record[field] = value
                self.assertNotEqual([], self.validate(record))

    def test_null_identity_fields_require_unknown_markers(self) -> None:
        for field in ("path", "source_sha256", "distribution", "distribution_version",
                      "source_commit", "source_dirty", "source_root"):
            with self.subTest(field=field):
                record = self.module_record()
                record[field] = None
                self.assertNotEqual([], self.validate(record))

    def test_non_null_identity_fields_reject_false_unknown_markers(self) -> None:
        for field in ("path", "source_sha256", "distribution", "distribution_version",
                      "source_commit", "source_dirty", "source_root"):
            with self.subTest(field=field):
                record = self.module_record()
                record["unknowns"] = [field]
                self.assertNotEqual([], self.validate(record))

    def test_unknown_markers_are_unique(self) -> None:
        record = self.module_record()
        record["path"] = None
        record["unknowns"] = ["path", "path"]
        self.assertNotEqual([], self.validate(record))


if __name__ == "__main__":
    unittest.main()
