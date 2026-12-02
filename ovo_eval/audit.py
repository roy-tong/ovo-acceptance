"""Audit evaluation assets for provenance, leakage, coverage and dataset integrity.

`validate` answers "can these files be scheduled". `audit` answers "are these
files trustworthy enough to evaluate anything". The second question catches
labels that overclaim provenance, private cases in a public tree, duplicated
prompts and incomplete corpora.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from . import registry

SCHEMA = "ovo.eval-asset-audit/1"
INPUT_CLASSES = ("synthetic", "public_corpus", "private_case", "real_authorized", "demo")
VARIANTS = ("happy_path", "ambiguous_intent", "incomplete_input",
            "contradictory_input", "adversarial", "open_domain")


def _error(code: str, path: str, message: str) -> Dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _warning(code: str, path: str, message: str) -> Dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _year(row: Dict[str, Any]) -> str:
    for key in ("created_at", "collected_at", "fetched_at"):
        match = re.search(r"\b(19|20)\d{2}\b", str(row.get(key) or ""))
        if match:
            return match.group(0)
    return "unknown"


def _case_docs(root: Path) -> List[Dict[str, Any]]:
    rows = []
    for path in registry.list_cases(root):
        doc = registry.load(path / "case.json")
        doc["_dir"] = path
        rows.append(doc)
    return rows


def _check_doc(case: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    path = Path(case["_dir"]) / str(case.get("checks_ref") or "")
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def _dataset_checks(root: Path, errors: List[Dict[str, str]],
                    warnings: List[Dict[str, str]],
                    info: List[Dict[str, str]]) -> Dict[str, Any]:
    datasets = root / "datasets"
    summary = {"manifests": 0, "records": 0, "products": {}}
    if not datasets.is_dir():
        warnings.append(_warning("DATASET_MISSING", "datasets",
                                 "no local corpus directory; evaluation stays fixture-based"))
        return summary
    for manifest_path in sorted(datasets.glob("*/manifest.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        summary["manifests"] += 1
        product = str(manifest.get("product") or manifest_path.parent.name)
        ref = str(manifest.get("corpus_ref") or "")
        if ref.startswith("benchmarks/"):
            corpus_path = root.parent / ref
        else:
            corpus_path = manifest_path.parent / (ref or "corpus.jsonl")
        if not corpus_path.is_file():
            errors.append(_error("DATASET_CORPUS_MISSING", str(manifest_path),
                                 "corpus file does not exist: %s" % ref))
            continue
        rows = _jsonl(corpus_path)
        pricing = "pricing" in corpus_path.name or "pricing_page" in (
            manifest.get("by_platform") or {})
        id_key = "source_id" if pricing else "record_id"
        product_key = "domains" if manifest.get("dataset_id") == "domain-corpus" else product
        summary["products"][product_key] = {"records": len(rows),
                                            "kind": "pricing_pages" if pricing else "corpus",
                                            "path": str(corpus_path.relative_to(root.parent))}
        summary["records"] += len(rows)
        years = Counter(_year(row) for row in rows)
        summary["products"][product_key].update({
            "cjk_rows": sum(1 for row in rows
                            if re.search(r"[\u4e00-\u9fff]", str(row.get("text") or ""))),
            "years": dict(sorted(years.items())),
            "quality_flags": dict(Counter(
                flag for row in rows for flag in (row.get("quality_flags") or []))),
        })
        if manifest.get("dataset_id") == "domain-corpus":
            if manifest.get("by_topic") != dict(sorted(Counter(
                    row.get("domain") for row in rows).items())):
                errors.append(_error("DATASET_DOMAIN_COUNT_MISMATCH", str(manifest_path),
                                     "manifest by_topic does not match corpus domains"))
            if manifest.get("by_platform") != dict(sorted(Counter(
                    row.get("source_platform") for row in rows).items())):
                errors.append(_error("DATASET_SOURCE_COUNT_MISMATCH", str(manifest_path),
                                     "manifest by_platform does not match corpus sources"))
            if manifest.get("cjk_count") != sum(1 for row in rows if row.get("cjk")):
                errors.append(_error("DATASET_CJK_MISMATCH", str(manifest_path),
                                     "manifest cjk_count does not match corpus"))
            hash_bad = sum(1 for row in rows
                           if row.get("text_hash") != "sha256:" + hashlib.sha256(
                               str(row.get("text") or "").encode("utf-8")).hexdigest())
            if hash_bad:
                errors.append(_error("DATASET_TEXT_HASH_MISMATCH", str(corpus_path),
                                     "%d rows do not use sha256(text)" % hash_bad))
            empty_dates = sum(1 for row in rows
                              if not str(row.get("created_at") or "").strip())
            if empty_dates:
                warnings.append(_warning("DOMAIN_CREATED_AT_MISSING", str(corpus_path),
                                         "%d rows have no created_at" % empty_dates))
            by_hash = {}
            for row in rows:
                by_hash.setdefault(row.get("text_hash"), set()).add(row.get("domain"))
            duplicates = sum(1 for count in Counter(
                row.get("text_hash") for row in rows).values() if count > 1)
            cross = sum(1 for domains in by_hash.values() if len(domains) > 1)
            if duplicates:
                info.append({"code": "DOMAIN_DUPLICATE_TEXT", "path": str(corpus_path),
                             "message": "%d duplicate text hashes; %d cross-domain"
                                        % (duplicates, cross)})
        if manifest.get("record_count") != len(rows):
            errors.append(_error("DATASET_COUNT_MISMATCH", str(manifest_path),
                                 "manifest says %s records, corpus has %d"
                                 % (manifest.get("record_count"), len(rows))))
        expected = str(manifest.get("sha256") or "")
        if expected and expected != _sha256(corpus_path):
            errors.append(_error("DATASET_HASH_MISMATCH", str(manifest_path),
                                 "manifest hash does not match corpus"))
        ids = [str(row.get(id_key) or "") for row in rows]
        if len(ids) != len(set(ids)):
            errors.append(_error("DATASET_DUPLICATE_ID", str(corpus_path),
                                 "duplicate %s values" % id_key))
        empty = [row.get(id_key) for row in rows
                 if not str(row.get("text") or "").strip()
                 and (not pricing or row.get("status") == 200)]
        if empty:
            errors.append(_error("DATASET_EMPTY_TEXT", str(corpus_path),
                                 "%d rows have empty text (first: %s)"
                                 % (len(empty), empty[0])))
        missing_source = [row.get(id_key) for row in rows
                          if not str(row.get("source_url") or row.get("url") or "").strip()]
        if missing_source:
            errors.append(_error("DATASET_NO_SOURCE", str(corpus_path),
                                 "%d rows have no source_url/url" % len(missing_source)))
    qa_path = datasets / "real-requests" / "public-qa.jsonl"
    if qa_path.is_file():
        qa_rows = _jsonl(qa_path)
        missing_license = [row.get("record_id") for row in qa_rows
                           if not str(row.get("license") or "").strip()]
        if missing_license:
            warnings.append(_warning("PUBLIC_QA_LICENSE_MISSING", str(qa_path),
                                     "%d public Q&A rows have no license (first: %s)"
                                     % (len(missing_license), missing_license[0])))
        summary["public_qa"] = {
            "rows": len(qa_rows),
            "source_types": dict(Counter(row.get("source_type") for row in qa_rows)),
            "missing_license": len(missing_license),
        }
    requests_path = datasets / "real-requests" / "requests.jsonl"
    if requests_path.is_file():
        requests = _jsonl(requests_path)
        ids = [str(row.get("request_id") or "") for row in requests]
        duplicate_ids = sorted({item for item in ids if ids.count(item) > 1})
        if duplicate_ids:
            by_id = {}
            for row in requests:
                by_id.setdefault(str(row.get("request_id")), []).append(row)
            exact = [request_id for request_id in duplicate_ids
                     if len({json.dumps(row, sort_keys=True, ensure_ascii=False)
                             for row in by_id[request_id]}) == 1]
            shared = [request_id for request_id in duplicate_ids if request_id not in exact]
            if exact:
                errors.append(_error("REQUEST_DUPLICATE_ID", str(requests_path),
                                     "exact duplicate requests: %s" % ", ".join(exact[:5])))
            if shared:
                warnings.append(_warning("REQUEST_SHARED_ID", str(requests_path),
                                         "%d request ids are reused by different tasks: %s"
                                         % (len(shared), ", ".join(shared[:5]))))
        missing = [row.get("request_id") for row in requests
                   if not all(str(row.get(key) or "").strip()
                              for key in ("user_need", "user_input", "expected_result",
                                          "acceptance", "source_ref"))]
        if missing:
            errors.append(_error("REQUEST_INCOMPLETE", str(requests_path),
                                 "%d requests miss core fields" % len(missing)))
        absolute = re.compile(r"(/Users/|/home/|[A-Za-z]:\\\\[A-Za-z]|/private/)")
        absolute_paths = sum(1 for row in requests
                             if absolute.search(json.dumps(row, ensure_ascii=False)))
        if absolute_paths:
            warnings.append(_warning("ABSOLUTE_PATHS_IN_PRIVATE_DATA", str(requests_path),
                                     "%d request rows contain absolute paths; keep this file "
                                     "local and redact before sharing" % absolute_paths))
        summary["requests"] = {
            "rows": len(requests),
            "unique_ids": len(set(ids)),
            "source_types": dict(Counter(row.get("source_type") for row in requests)),
            "absolute_path_rows": absolute_paths,
        }
    return summary


def audit(root: Optional[Path] = None,
          private_root: Optional[Path] = None) -> Dict[str, Any]:
    root = Path(root) if root else registry.default_root()
    errors: List[Dict[str, str]] = []
    warnings: List[Dict[str, str]] = []
    info: List[Dict[str, str]] = []
    data = registry.load_catalog(root)
    cases = _case_docs(root)
    private_cases = _case_docs(Path(private_root)) if private_root else []
    all_cases = cases + private_cases
    if private_cases:
        for case in private_cases:
            if case.get("visibility") != "private":
                errors.append(_error("PRIVATE_VISIBILITY", case.get("case_id"),
                                     "cases under --private-root must be private"))
    by_product = Counter(case.get("product") for case in all_cases)
    by_input = Counter(case.get("input_class") for case in all_cases)
    by_variant = Counter(case.get("variant") for case in all_cases)
    by_visibility = Counter(case.get("visibility") for case in all_cases)
    missing_input_class = [case.get("case_id") for case in all_cases
                           if case.get("input_class") not in INPUT_CLASSES]
    if missing_input_class:
        errors.append(_error("INPUT_CLASS_UNKNOWN", "cases",
                             "%d cases use an unregistered input_class: %s"
                             % (len(missing_input_class),
                                ", ".join(map(str, missing_input_class[:5])))))

    unconsented = [case for case in all_cases
                   if case.get("input_class") == "real_authorized"
                   and not case.get("authorization_refs")
                   and not case.get("consent_ref")]
    if unconsented:
        errors.append(_error("REAL_AUTHORIZED_WITHOUT_CONSENT", "cases",
                             "%d real_authorized cases have neither authorization_refs "
                             "nor consent_ref: %s"
                             % (len(unconsented),
                                ", ".join(str(case.get("case_id")) for case in unconsented[:8]))))
    public_real = [case for case in all_cases
                   if case.get("input_class") == "real_authorized"
                   and case.get("visibility") == "public"]
    if public_real:
        warnings.append(_warning("REAL_AUTHORIZED_PUBLIC", "cases",
                                 "%d real_authorized cases are public; confirm the consent "
                                 "covers redistribution" % len(public_real)))
    private_public_root = [case for case in cases
                           if case.get("input_class") == "private_case"
                           or case.get("visibility") == "private"]
    if private_public_root:
        warnings.append(_warning("PRIVATE_IN_PUBLIC_TREE", "cases",
                                 "%d private cases live under benchmarks/cases; move them "
                                 "to --private-root before publishing" % len(private_public_root)))
    bad_private_visibility = [case for case in all_cases
                              if case.get("input_class") == "private_case"
                              and case.get("visibility") != "private"]
    if bad_private_visibility:
        errors.append(_error("PRIVATE_CASE_PUBLIC", "cases",
                             "%d private_case inputs are marked public: %s"
                             % (len(bad_private_visibility),
                                ", ".join(str(case.get("case_id"))
                                          for case in bad_private_visibility[:5]))))

    # Duplicate prompts: same prompt across different scenarios is a routing
    # ambiguity; same prompt with different inputs can be a deliberate variant.
    prompt_groups: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    for case in all_cases:
        path = Path(case["_dir"]) / str(case.get("user_prompt_ref") or "")
        if path.is_file():
            prompt_groups[str(path.read_text(encoding="utf-8").strip())].append({
                "case_id": str(case.get("case_id")),
                "scenario_id": str(case.get("scenario_id")),
                "prompt_family": str(case.get("prompt_family") or ""),
                "reuse_reason": str(case.get("reuse_reason") or ""),
            })
    duplicate_prompts = [group for group in prompt_groups.values() if len(group) > 1]
    cross_scenario = []
    within_scenario = []
    for group in duplicate_prompts:
        scenarios = {item["scenario_id"] for item in group}
        target = cross_scenario if len(scenarios) > 1 else within_scenario
        target.append(group)
    declared_reuse = []
    undeclared_reuse = []
    for group in cross_scenario:
        families = {item["prompt_family"] for item in group}
        reasons = {item["reuse_reason"] for item in group}
        if len(families) == 1 and "" not in families and "" not in reasons:
            declared_reuse.append(group)
        else:
            undeclared_reuse.append(group)
    if undeclared_reuse:
        warnings.append(_warning("PROMPT_REUSED_ACROSS_SCENARIOS", "cases",
                                 "%d prompts are reused across scenarios without "
                                 "prompt_family/reuse_reason: %s"
                                 % (len(undeclared_reuse),
                                    "; ".join(", ".join(item["case_id"] for item in group[:4])
                                              for group in undeclared_reuse[:3]))))
    if declared_reuse:
        info.append({"code": "PROMPT_REUSED_WITH_REASON", "path": "cases",
                     "message": "%d cross-scenario prompt groups declare a "
                                "prompt_family/reuse_reason" % len(declared_reuse)})
    if within_scenario:
        info.append({"code": "PROMPT_REUSED_WITHIN_SCENARIO", "path": "cases",
                     "message": "%d prompts are reused by variants of the same scenario"
                                % len(within_scenario)})

    # Variant coverage.
    variant_by_product: Dict[str, Dict[str, int]] = {}
    for capability in data["capabilities"].values():
        variant_by_product.setdefault(str(capability.get("product")), {})
    for case in all_cases:
        product = str(case.get("product"))
        variant = str(case.get("variant"))
        variant_by_product.setdefault(product, {})
        variant_by_product[product][variant] = variant_by_product[product].get(variant, 0) + 1
    variant_gaps_by_product = {}
    for product, counts in sorted(variant_by_product.items()):
        missing = [variant for variant in VARIANTS if counts.get(variant, 0) == 0]
        variant_gaps_by_product[product] = missing
        if missing:
            info.append({"code": "VARIANT_GAP_PRODUCT", "path": product,
                         "message": "missing case variants: %s" % ", ".join(missing)})
    global_missing = [variant for variant in VARIANTS if by_variant.get(variant, 0) == 0]
    if global_missing:
        warnings.append(_warning("VARIANT_GAP_GLOBAL", "cases",
                                 "no case at all for variants: %s"
                                 % ", ".join(global_missing)))

    # Suite coverage.
    suite_cases = {case_id for suite in data["suites"].values()
                   for case_id in suite.get("case_ids") or []}
    indexed = {case_id for scenario in data["scenarios"].values()
               for case_id in scenario.get("case_refs") or []}
    unassigned = sorted(indexed - suite_cases)
    if unassigned:
        warnings.append(_warning("CASE_NOT_IN_SUITE", "cases",
                                 "%d indexed cases are in no suite: %s"
                                 % (len(unassigned), ", ".join(unassigned[:8]))))
    unknown_suite = sorted(suite_cases - {case.get("case_id") for case in all_cases})
    if unknown_suite:
        errors.append(_error("SUITE_UNKNOWN_CASE", "suites",
                             "suites reference missing cases: %s"
                             % ", ".join(unknown_suite[:8])))

    # Deterministic check quality.
    check_types = Counter()
    no_checks = []
    only_presence = []
    for case in all_cases:
        doc = _check_doc(case)
        checks = (doc or {}).get("checks") or []
        types = [str(check.get("type")) for check in checks if isinstance(check, dict)]
        check_types.update(types)
        if not checks:
            no_checks.append(str(case.get("case_id")))
        elif set(types) == {"file_exists"}:
            only_presence.append(str(case.get("case_id")))
    if no_checks:
        errors.append(_error("CASE_NO_CHECKS", "cases",
                             "%d cases have no deterministic checks: %s"
                             % (len(no_checks), ", ".join(no_checks[:5]))))
    if only_presence:
        warnings.append(_warning("CHECKS_ONLY_PRESENCE", "cases",
                                 "%d cases only check file presence: %s"
                                 % (len(only_presence), ", ".join(only_presence[:5]))))

    # Public-case PII and provenance completeness.
    public_email = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    public_abs = re.compile(r"(/Users/|/home/|[A-Za-z]:\\\\[A-Za-z]|/private/)")
    pii_cases = []
    for case in cases:
        if case.get("visibility") != "public":
            continue
        for path in Path(case["_dir"]).rglob("*"):
            if not path.is_file() or path.suffix.lower() not in (
                    ".json", ".jsonl", ".md", ".txt", ".csv"):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if public_email.search(text) or public_abs.search(text):
                pii_cases.append("%s:%s" % (case.get("case_id"), path.name))
                break
    if pii_cases:
        warnings.append(_warning("PII_IN_PUBLIC_CASE", "cases",
                                 "%d public cases still contain email/absolute paths: %s"
                                 % (len(pii_cases), ", ".join(pii_cases[:6]))))
    missing_sources = [case for case in all_cases
                       if case.get("input_class") in ("public_corpus", "private_case",
                                                       "real_authorized")
                       and not case.get("source_refs")]
    if missing_sources:
        warnings.append(_warning("SOURCE_REFS_MISSING", "cases",
                                 "%d non-synthetic cases have no source_refs: %s"
                                 % (len(missing_sources),
                                    ", ".join(str(case.get("case_id"))
                                              for case in missing_sources[:6]))))

    # Maturity and provenance consistency.
    overclaimed = [case for case in all_cases
                   if case.get("target_maturity") in ("C4", "C5")
                   and case.get("input_class") != "real_authorized"]
    if overclaimed:
        errors.append(_error("MATURITY_OVERCLAIM", "cases",
                             "%d C4/C5 cases do not use real_authorized input: %s"
                             % (len(overclaimed),
                                ", ".join(str(case.get("case_id")) for case in overclaimed[:5]))))

    scenario_ids = set(data["scenarios"])
    public_scenarios = {str(case.get("scenario_id")) for case in cases}
    private_scenarios = {str(case.get("scenario_id")) for case in private_cases}
    missing_scenarios = sorted(scenario_ids - public_scenarios - private_scenarios)
    scenario_caps = {scenario_id: set(scenario.get("capability_ids") or [])
                     for scenario_id, scenario in data["scenarios"].items()}
    covered_capabilities = set()
    for case in all_cases:
        covered_capabilities.update(scenario_caps.get(str(case.get("scenario_id")), set()))
    missing_capabilities = sorted(set(data["capabilities"]) - covered_capabilities)
    dataset_summary = _dataset_checks(root, errors, warnings, info)
    return {
        "schema": SCHEMA,
        "root": str(root),
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "info": info,
        "metrics": {
            "cases": len(all_cases),
            "public_cases": len(cases),
            "private_root_cases": len(private_cases),
            "by_product": dict(sorted(by_product.items())),
            "by_input_class": dict(sorted(by_input.items())),
            "by_variant": dict(sorted(by_variant.items())),
            "by_visibility": dict(sorted(by_visibility.items())),
            "variant_by_product": {key: dict(sorted(value.items()))
                                   for key, value in sorted(variant_by_product.items())},
            "variant_gaps_by_product": variant_gaps_by_product,
            "check_types": dict(sorted(check_types.items())),
            "suite_cases": len(suite_cases),
            "indexed_cases": len(indexed),
            "unassigned_cases": len(unassigned),
            "selftest": {
                "covered": sum(1 for case in all_cases
                               if (Path(case["_dir"]) / "selftest" / "valid").is_dir()
                               and (Path(case["_dir"]) / "selftest" / "invalid").is_dir()),
                "total": len(all_cases),
            },
            "coverage": {
                "scenarios_public": len(public_scenarios),
                "scenarios_private_root": len(private_scenarios),
                "scenarios_combined": len(public_scenarios | private_scenarios),
                "scenarios_total": len(scenario_ids),
                "scenario_gaps": missing_scenarios,
                "capabilities_with_case": len(covered_capabilities),
                "capabilities_without_case": missing_capabilities,
                "capabilities_total": len(data["capabilities"]),
            },
            "datasets": dataset_summary,
        },
        "boundary": "An asset audit is not an evaluation result. It flags labels, "
                    "coverage and leakage risks before any run; missing evidence "
                    "stays missing.",
    }


__all__ = ["SCHEMA", "INPUT_CLASSES", "VARIANTS", "audit"]
