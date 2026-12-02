"""Ablation planning: compare a full product with module variants.

The plan is executable only when the product can install the named variants.
Until then it stays ``needs_product_variant``; it never fabricates an ablation
result.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from . import registry

MODULES_SCHEMA = "ovo.eval-module-registry/1"
PLAN_SCHEMA = "ovo.eval-ablation-plan/1"
VARIANTS = (
    ("full", "完整产品", "none"),
    ("no_module", "移除待评估模块", "product variant without the module"),
    ("host_replacement", "用宿主原生能力替代模块", "host-only variant"),
    ("external_replacement", "用成熟外部组件替代模块", "external component variant"),
    ("minimal", "保留完成任务所需的最小能力集", "minimal product variant"),
)


def validate_modules(doc: Dict[str, Any]) -> List[Dict[str, str]]:
    errors = []
    if not isinstance(doc, dict) or doc.get("schema") != MODULES_SCHEMA:
        return [{"code": "SCHEMA", "path": "schema", "message": "must be %s" % MODULES_SCHEMA}]
    if not isinstance(doc.get("product"), str) or not doc["product"].strip():
        errors.append({"code": "PRODUCT", "path": "product", "message": "must be non-empty"})
    modules = doc.get("modules")
    if not isinstance(modules, list) or not modules:
        return errors + [{"code": "MODULES", "path": "modules", "message": "must be non-empty"}]
    ids = []
    for index, module in enumerate(modules):
        path = "modules[%d]" % index
        if not isinstance(module, dict):
            errors.append({"code": "TYPE", "path": path, "message": "must be an object"})
            continue
        module_id = module.get("module_id")
        if not isinstance(module_id, str) or not module_id.strip():
            errors.append({"code": "MODULE_ID", "path": path + ".module_id",
                           "message": "must be non-empty"})
        else:
            ids.append(module_id)
        for key in ("name", "hypothesis", "metric"):
            if not isinstance(module.get(key), str) or not module[key].strip():
                errors.append({"code": "TEXT", "path": path + "." + key,
                               "message": "must be non-empty"})
    if len(ids) != len(set(ids)):
        errors.append({"code": "DUPLICATE", "path": "modules.module_id",
                       "message": "module ids must be unique"})
    return errors


def build_plan(root: Path, product: str, module_id: str, suite_id: str,
               hosts: List[str], repetitions: int = 1) -> Dict[str, Any]:
    root = Path(root)
    modules_doc = registry.load(root / "modules" / ("%s.json" % product))
    errors = validate_modules(modules_doc)
    if errors:
        raise ValueError("module registry invalid: %s" % errors[0]["message"])
    module = next((row for row in modules_doc["modules"]
                   if row.get("module_id") == module_id), None)
    if module is None:
        raise ValueError("module %r is not registered for %s" % (module_id, product))
    data = registry.load_catalog(root)
    suite = data["suites"].get(suite_id)
    if suite is None or suite.get("status") != "ready":
        raise ValueError("suite %r is not ready" % suite_id)
    if not isinstance(repetitions, int) or isinstance(repetitions, bool) or repetitions < 1:
        raise ValueError("repetitions must be a positive integer")
    cases = list(suite.get("case_ids") or [])
    sessions = len(cases) * len(hosts) * len(VARIANTS) * repetitions
    return {
        "schema": PLAN_SCHEMA,
        "ablation_id": "ABL-%s-%s-%s" % (product, module_id, suite_id),
        "product": product,
        "module": module,
        "suite_id": suite_id,
        "cases": cases,
        "hosts": list(hosts),
        "repetitions": repetitions,
        "variants": [{"variant_id": variant_id, "description": description,
                      "requires": requires}
                     for variant_id, description, requires in VARIANTS],
        "agent_sessions": sessions,
        "status": "needs_product_variant",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "decision_rules": {
            "keep_and_strengthen": "clear quality gain",
            "keep": "reduces human minutes or cost",
            "demote_to_compatibility": "only helps weaker models",
            "return_to_host": "host capability is equivalent",
            "replace_with_external": "external component is better",
            "delete_candidate": "adds cost without quality gain",
            "load_by_scenario": "only helps specific scenarios",
        },
        "boundary": "A planning document. No variant was installed or run, so no "
                    "ablation gain is claimed.",
    }


__all__ = ["MODULES_SCHEMA", "PLAN_SCHEMA", "VARIANTS", "validate_modules",
           "build_plan"]
