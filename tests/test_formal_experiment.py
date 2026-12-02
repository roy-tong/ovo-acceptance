from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ovo_acceptance import formal_experiment, model

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def experiment_document():
    doc = {
        "schema": "ovo.experiment-contract/1",
        "experiment_id": "EXP-FORMAL-001",
        "origin_product": "askovo",
        "origin_version": "1.0.0",
        "task_id": "paired-agent-tasks",
        "title": "Paired product and baseline comparison",
        "state": "completed",
        "hypothesis": {
            "statement": "The product arm has a higher accepted-delivery rate.",
            "falsification_condition": "The product arm does not exceed baseline.",
        },
        "design": {
            "experiment_type": "controlled_trial",
            "unit_of_analysis": "fresh_task_run",
            "population": "Authorized evaluation tasks",
            "assignment": "paired",
            "arms": [
                {"arm_id": "product", "role": "treatment", "description": "OVO product",
                 "planned_sample_size": 1},
                {"arm_id": "baseline", "role": "control", "description": "General agent",
                 "planned_sample_size": 1},
            ],
            "primary_metrics": [
                {"metric_id": "accepted_delivery", "definition": "Accepted low-touch delivery rate",
                 "unit": "ratio", "direction": "increase"},
            ],
            "comparability": {
                "same_task_set": True,
                "same_acceptance_rubric": True,
                "same_budget": True,
                "controlled_variables": ["input", "authorization", "host", "model"],
                "known_differences": ["product"],
            },
        },
        "window": {"start": "2026-11-25T00:00:00Z", "end": "2026-11-26T00:00:00Z"},
        "stop_conditions": ["Stop after the registered pair."],
        "external_actions": False,
        "authorization_refs": ["authorization-manifest"],
        "registered_by": "experiment-owner",
        "registered_at": "2026-11-24T12:00:00Z",
        "design_sha256": "",
        "observations": [],
        "outcome": {
            "status": "not_evaluated", "causality": "not_claimed", "evidence_refs": [],
            "evaluated_by": "", "evaluated_at": "", "notes": "Descriptive comparison only.",
        },
    }
    doc["design_sha256"] = model.experiment_design_hash(doc)
    return doc


def run_document(run_id, arm, input_hash, authorization_hash, artifact_hash):
    return {
        "schema": "ovo.agent-e2e-run/1",
        "run_id": run_id,
        "case_id": "A-E2E-01",
        "arm": arm,
        "product": "askovo",
        "input_class": "real_authorized",
        "agent": {"host": "fixture-host", "model": "fixture-model", "session_ref": run_id},
        "fresh_session": True,
        "natural_language_task": True,
        "solution_hints_provided": False,
        "started_at": "2026-11-25T00:00:00Z",
        "finished_at": "2026-11-25T00:10:00Z",
        "outcome": "REAL_SUCCESS",
        "external_result_observed": False,
        "evidence": {
            "session_transcript_ref": run_id + "-transcript",
            "tool_trace_ref": run_id + "-trace",
            "deliverable_refs": [run_id + "-deliverable"],
            "human_review_ref": run_id + "-review",
        },
        "human_review": {
            "reviewed_by": "buyer-owner", "reviewed_at": "2026-11-25T00:11:00Z",
            "accepted": True, "minutes": 1,
        },
        "defect_ids": [],
        "release": {
            "version": "1.0.0" if arm == "product" else "baseline-1",
            "commit": ("a" if arm == "product" else "b") * 40,
            "artifact_sha256": artifact_hash,
        },
        "task_class": "unseen_task",
        "preregistered": True,
        "preregistration_ref": "experiment.json#EXP-FORMAL-001",
        "experiment_id": "EXP-FORMAL-001",
        "experiment_arm_id": arm,
        "experiment_design_sha256": "",
        "paired_input_manifest_sha256": input_hash,
        "authorization_manifest_sha256": authorization_hash,
        "reuse_or_adoption_claim": False,
    }


class FormalExperimentTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        root = Path(self.tempdir.name)
        self.input_path = root / "input.json"
        self.authorization_path = root / "authorization.json"
        self.product_artifact = root / "product.txt"
        self.baseline_artifact = root / "baseline.txt"
        self.input_path.write_bytes(b'{"task":"same","materials":["brief"]}')
        self.authorization_path.write_bytes(b'{"authorized":true,"owner":"buyer-owner"}')
        self.product_artifact.write_bytes(b"product artifact bytes")
        self.baseline_artifact.write_bytes(b"baseline artifact bytes")
        self.input_hash = digest(self.input_path)
        self.authorization_hash = digest(self.authorization_path)
        self.experiment = experiment_document()
        self.runs = [
            run_document("product-01", "product", self.input_hash,
                         self.authorization_hash, digest(self.product_artifact)),
            run_document("baseline-01", "baseline", self.input_hash,
                         self.authorization_hash, digest(self.baseline_artifact)),
        ]
        for run in self.runs:
            run["experiment_design_sha256"] = self.experiment["design_sha256"]
        self.manifests = {
            "paired_input": {"path": str(self.input_path), "sha256": self.input_hash},
            "authorization": {
                "path": str(self.authorization_path), "sha256": self.authorization_hash,
            },
            "artifacts": {
                "product-01": {"path": str(self.product_artifact),
                               "sha256": digest(self.product_artifact)},
                "baseline-01": {"path": str(self.baseline_artifact),
                                "sha256": digest(self.baseline_artifact)},
            },
        }

    def tearDown(self):
        self.tempdir.cleanup()

    def reset_fixture(self):
        self.tearDown()
        self.setUp()

    def validate(self, experiment=None, runs=None, manifests="default"):
        return formal_experiment.validate(
            copy.deepcopy(self.experiment if experiment is None else experiment),
            copy.deepcopy(self.runs if runs is None else runs),
            copy.deepcopy(self.manifests if manifests == "default" else manifests),
        )

    def codes(self, result):
        return [item["code"] for item in result["errors"]]

    def test_valid_ordinary_formal_experiment_does_not_need_second_task(self):
        result = self.validate()
        self.assertTrue(result["ok"], result)
        self.assertEqual("ovo.formal-experiment-validation/1", result["schema"])
        self.assertEqual("VALID", result["status"])

    def test_baseline_needs_no_release_but_product_artifact_remains_required(self):
        del self.runs[1]["release"]
        del self.manifests["artifacts"]["baseline-01"]
        result = self.validate()
        self.assertTrue(result["ok"], result)
        self.assertEqual("VALID", result["status"])

        del self.runs[0]["release"]["artifact_sha256"]
        result = self.validate()
        self.assertFalse(result["ok"])
        self.assertIn("ARTIFACT_DIGEST_REQUIRED", self.codes(result))

    def test_voluntary_baseline_artifact_is_recomputed(self):
        self.baseline_artifact.write_bytes(b"tampered baseline artifact")
        result = self.validate()
        self.assertFalse(result["ok"])
        self.assertIn("ARTIFACT_DIGEST_MISMATCH", self.codes(result))

    def test_formal_experiment_requires_at_least_one_run_pair(self):
        result = self.validate(runs=[])
        self.assertFalse(result["ok"])
        self.assertIn("RUNS_REQUIRED", self.codes(result))

    def test_registration_timestamp_and_design_hash_are_enforced(self):
        self.experiment["design_sha256"] = "sha256:" + "0" * 64
        self.assertIn("DESIGN_FINGERPRINT_MISMATCH", self.codes(self.validate()))

        self.experiment = experiment_document()
        self.runs[0]["started_at"] = "2026-11-24T11:00:00Z"
        self.assertIn("RUN_BEFORE_REGISTRATION", self.codes(self.validate()))

        self.runs = [
            run_document("product-01", "product", self.input_hash,
                         self.authorization_hash, digest(self.product_artifact)),
            run_document("baseline-01", "baseline", self.input_hash,
                         self.authorization_hash, digest(self.baseline_artifact)),
        ]
        for run in self.runs:
            run["experiment_design_sha256"] = self.experiment["design_sha256"]
        self.runs[0]["experiment_design_sha256"] = "sha256:" + "0" * 64
        self.assertIn("DESIGN_BINDING_MISMATCH", self.codes(self.validate()))

    def test_paired_input_manifest_is_required_matched_and_recomputed(self):
        del self.runs[0]["paired_input_manifest_sha256"]
        self.assertIn("PAIRED_INPUT_MANIFEST_REQUIRED", self.codes(self.validate()))

        self.reset_fixture()
        self.runs[0]["paired_input_manifest_sha256"] = "sha256:" + "0" * 64
        self.assertIn("PAIRED_INPUT_MISMATCH", self.codes(self.validate()))

        self.reset_fixture()
        self.manifests["paired_input"]["sha256"] = self.input_hash
        self.input_path.write_bytes(b"different actual input")
        codes = self.codes(self.validate())
        self.assertIn("PAIRED_INPUT_MANIFEST_MISMATCH", codes)

    def test_authorization_manifest_is_required_matched_and_recomputed(self):
        del self.runs[0]["authorization_manifest_sha256"]
        self.assertIn("AUTHORIZATION_MANIFEST_REQUIRED", self.codes(self.validate()))

        self.reset_fixture()
        self.runs[1]["authorization_manifest_sha256"] = "sha256:" + "0" * 64
        self.assertIn("AUTHORIZATION_MISMATCH", self.codes(self.validate()))

        self.reset_fixture()
        self.authorization_path.write_bytes(b"different actual authorization")
        self.assertIn("AUTHORIZATION_MANIFEST_MISMATCH", self.codes(self.validate()))

    def test_artifact_digest_is_recomputed_from_supplied_bytes(self):
        self.product_artifact.write_bytes(b"tampered artifact")
        self.assertIn("ARTIFACT_DIGEST_MISMATCH", self.codes(self.validate()))

    def test_host_and_model_must_be_comparable_within_a_pair(self):
        self.runs[1]["agent"]["host"] = "other-host"
        self.assertIn("HOST_MODEL_MISMATCH", self.codes(self.validate()))
        self.runs[1]["agent"]["host"] = "fixture-host"
        self.runs[1]["agent"]["model"] = "other-model"
        self.assertIn("HOST_MODEL_MISMATCH", self.codes(self.validate()))

    def test_non_family_run_product_must_match_experiment_origin(self):
        self.runs[0]["product"] = "growovo"
        result = self.validate()
        self.assertIn("ORIGIN_PRODUCT_MISMATCH", self.codes(result))
        self.assertIn("PAIR_PRODUCT_MISMATCH", self.codes(result))

    def test_paired_arms_must_use_the_same_product(self):
        self.runs[1]["product"] = "growovo"
        result = self.validate()
        self.assertIn("PAIR_PRODUCT_MISMATCH", self.codes(result))

    def test_family_origin_fails_closed_without_a_registered_product_set(self):
        self.experiment["origin_product"] = "family"
        result = self.validate()
        self.assertFalse(result["ok"])
        self.assertIn("FAMILY_PRODUCT_SET_REQUIRED", self.codes(result))
        error = next(item for item in result["errors"]
                     if item["code"] == "FAMILY_PRODUCT_SET_REQUIRED")
        self.assertIn("explicit registered product set", error["message"])

    def test_completed_requires_the_registered_sample_size_for_every_arm(self):
        for arm in self.experiment["design"]["arms"]:
            arm["planned_sample_size"] = 2
        self.experiment["design_sha256"] = model.experiment_design_hash(self.experiment)
        for run in self.runs:
            run["experiment_design_sha256"] = self.experiment["design_sha256"]

        result = self.validate()
        self.assertFalse(result["ok"])
        mismatches = [item for item in result["errors"]
                      if item["code"] == "PLANNED_SAMPLE_SIZE_MISMATCH"]
        self.assertEqual(2, len(mismatches), result)
        self.assertTrue(all("over-sampling" in item["message"] for item in mismatches))

        self.experiment["state"] = "running"
        running = self.validate()
        self.assertTrue(running["ok"], running)

    def test_completed_rejects_missing_and_unregistered_arms(self):
        self.experiment["design"]["arms"].append({
            "arm_id": "second-treatment", "role": "treatment",
            "description": "Registered but unobserved arm", "planned_sample_size": 1,
        })
        self.experiment["design_sha256"] = model.experiment_design_hash(self.experiment)
        for run in self.runs:
            run["experiment_design_sha256"] = self.experiment["design_sha256"]
        self.assertIn("REGISTERED_ARM_MISSING", self.codes(self.validate()))

        self.runs[0]["experiment_arm_id"] = "unregistered"
        self.assertIn("ARM_BINDING_MISMATCH", self.codes(self.validate()))

    def test_second_task_is_required_only_for_reuse_or_adoption_claims(self):
        for run in self.runs:
            run["reuse_or_adoption_claim"] = True
        self.assertIn("SECOND_TASK_REQUIRED", self.codes(self.validate()))

        second = copy.deepcopy(self.runs)
        for run, original in zip(second, self.runs):
            run["run_id"] = original["run_id"].replace("01", "02")
            run["case_id"] = "A-E2E-02"
            run["reuse_or_adoption_claim"] = False
            self.manifests["artifacts"][run["run_id"]] = copy.deepcopy(
                self.manifests["artifacts"][original["run_id"]])
            run["agent"]["session_ref"] = run["run_id"]
            run["started_at"] = "2026-11-25T01:00:00Z"
            run["finished_at"] = "2026-11-25T01:10:00Z"
            run["human_review"]["reviewed_at"] = "2026-11-25T01:11:00Z"
            original["second_task_ref"] = run["run_id"]
        self.runs.extend(second)
        result = self.validate()
        self.assertTrue(result["ok"], result)

        self.runs[2]["started_at"] = "2026-11-25T00:05:00Z"
        self.runs[2]["finished_at"] = "2026-11-25T00:06:00Z"
        self.assertIn("SECOND_TASK_CHRONOLOGY", self.codes(self.validate()))

    def test_second_task_must_have_accepted_delivery_evidence(self):
        for run in self.runs:
            run["reuse_or_adoption_claim"] = True
        second = copy.deepcopy(self.runs)
        for run, original in zip(second, self.runs):
            run["run_id"] = original["run_id"].replace("01", "02")
            run["case_id"] = "A-E2E-02"
            run["reuse_or_adoption_claim"] = False
            self.manifests["artifacts"][run["run_id"]] = copy.deepcopy(
                self.manifests["artifacts"][original["run_id"]])
            run["started_at"] = "2026-11-25T01:00:00Z"
            run["finished_at"] = "2026-11-25T01:10:00Z"
            original["second_task_ref"] = run["run_id"]
        second[0]["evidence"]["deliverable_refs"] = []
        self.runs.extend(second)
        codes = self.codes(self.validate())
        self.assertIn("SUCCESS_WITHOUT_DELIVERABLE", codes)
        self.assertIn("SECOND_TASK_EVIDENCE", codes)

    def test_schema_invalid_runs_return_invalid_instead_of_raising(self):
        mutations = (
            ("agent", ["not-an-object"]),
            ("release", ["not-an-object"]),
            ("run_id", ["unhashable"]),
            ("run_id", {"unhashable": True}),
            ("case_id", ["unhashable"]),
            ("case_id", {"unhashable": True}),
        )
        for field, value in mutations:
            with self.subTest(field=field, value=value):
                runs = copy.deepcopy(self.runs)
                runs[0][field] = value
                result = self.validate(runs=runs)
                self.assertFalse(result["ok"])
                self.assertEqual("INVALID", result["status"])
                self.assertIn("TYPE", self.codes(result))

    def test_cli_reports_malformed_run_without_traceback(self):
        root = Path(self.tempdir.name)
        experiment_path = root / "experiment.json"
        experiment_path.write_text(json.dumps(self.experiment), encoding="utf-8")
        self.runs[0]["run_id"] = ["unhashable"]
        run_paths = []
        for index, run in enumerate(self.runs):
            path = root / ("malformed-run-%d.json" % index)
            path.write_text(json.dumps(run), encoding="utf-8")
            run_paths.append(str(path))
        manifest_path = root / "manifests.json"
        manifest_path.write_text(json.dumps(self.manifests), encoding="utf-8")
        result = subprocess.run([
            sys.executable, "-m", "ovo_acceptance", "experiment-verify",
            str(experiment_path), *run_paths, "--manifests", str(manifest_path), "--json",
        ], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(1, result.returncode, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr + result.stdout)
        self.assertEqual("INVALID", json.loads(result.stdout)["status"])

    def test_unreadable_manifests_emit_only_the_specific_error(self):
        entries = (
            ("paired_input",),
            ("authorization",),
            ("artifacts", "product-01"),
        )
        for keys in entries:
            with self.subTest(entry=keys):
                self.reset_fixture()
                entry = self.manifests[keys[0]]
                if len(keys) == 2:
                    entry = entry[keys[1]]
                entry["path"] = str(Path(self.tempdir.name) / "does-not-exist")
                result = self.validate()
                self.assertEqual(["MANIFEST_UNREADABLE"], self.codes(result), result)

    def test_non_dict_experiment_window_and_design_return_invalid(self):
        for field, value in (("window", ["not-an-object"]),
                             ("design", "not-an-object")):
            with self.subTest(field=field):
                experiment = copy.deepcopy(self.experiment)
                experiment[field] = value
                result = self.validate(experiment=experiment)
                self.assertFalse(result["ok"])
                self.assertEqual("INVALID", result["status"])
                self.assertIn("TYPE", self.codes(result))

    def test_manifest_paths_must_be_nonempty_strings(self):
        entries = (
            ("paired_input",),
            ("authorization",),
            ("artifacts", "product-01"),
        )
        for keys in entries:
            for value in (["not", "a", "path"], {"not": "a path"}, ""):
                with self.subTest(entry=keys, value=value):
                    self.reset_fixture()
                    entry = self.manifests[keys[0]]
                    if len(keys) == 2:
                        entry = entry[keys[1]]
                    entry["path"] = value
                    result = self.validate()
                    self.assertFalse(result["ok"])
                    self.assertEqual("INVALID", result["status"])
                    self.assertEqual(["MANIFEST_PATH_INVALID"], self.codes(result), result)

    def test_representative_structural_malformed_input_sweep(self):
        cases = (
            ("experiment", "window", []),
            ("experiment", "design", {"arms": [{"arm_id": [], "role": "control"}]}),
            ("run", "agent", None),
            ("run", "evidence", []),
            ("run", "human_review", "not-an-object"),
            ("run", "arm", []),
            ("run", "experiment_arm_id", []),
            ("run", "second_task_ref", {"not": "a string"}),
            ("manifest", "paired_input", {"path": {"not": "a string"}}),
        )
        for target, field, value in cases:
            with self.subTest(target=target, field=field):
                experiment = copy.deepcopy(self.experiment)
                runs = copy.deepcopy(self.runs)
                manifests = copy.deepcopy(self.manifests)
                if target == "experiment":
                    experiment[field] = value
                elif target == "run":
                    runs[0][field] = value
                else:
                    manifests[field] = value
                result = formal_experiment.validate(experiment, runs, manifests)
                self.assertFalse(result["ok"])
                self.assertEqual("INVALID", result["status"])
                self.assertTrue(result["errors"])

    def test_generic_historical_run_remains_valid_without_formal_fields(self):
        generic = model.load_json(ROOT / "examples" / "agent-e2e-refusal.json")
        self.assertEqual([], model.validate_document(generic, "agent_e2e"))

    def test_cli_verifies_experiment_runs_and_manifests(self):
        root = Path(self.tempdir.name)
        experiment_path = root / "experiment.json"
        experiment_path.write_text(json.dumps(self.experiment), encoding="utf-8")
        run_paths = []
        for run in self.runs:
            path = root / (run["run_id"] + ".json")
            path.write_text(json.dumps(run), encoding="utf-8")
            run_paths.append(str(path))
        manifest_path = root / "manifests.json"
        manifest_path.write_text(json.dumps(self.manifests), encoding="utf-8")
        result = subprocess.run([
            sys.executable, "-m", "ovo_acceptance", "experiment-verify",
            str(experiment_path), *run_paths, "--manifests", str(manifest_path), "--json",
        ], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertTrue(json.loads(result.stdout)["ok"])

        self.product_artifact.write_bytes(b"changed after registration")
        result = subprocess.run([
            sys.executable, "-m", "ovo_acceptance", "experiment-verify",
            str(experiment_path), *run_paths, "--manifests", str(manifest_path), "--json",
        ], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(1, result.returncode, result.stderr + result.stdout)
        self.assertIn("ARTIFACT_DIGEST_MISMATCH", result.stdout)


if __name__ == "__main__":
    unittest.main()
