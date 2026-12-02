#!/usr/bin/env python3
"""Promote a private case to real_authorized after a signed consent exists."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "benchmarks-private"
REQUIRED = ("consent_ref", "authorized_by", "authorized_at", "scope",
            "redistribution", "retention", "withdrawal", "accepted_by",
            "accepted_at", "acceptance", "signature")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True)
    parser.add_argument("--consent", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    source = PRIVATE / "cases" / args.case
    if not (source / "case.json").is_file():
        raise SystemExit("private case not found: %s" % source)
    consent = json.loads(args.consent.read_text(encoding="utf-8"))
    missing = [key for key in REQUIRED
               if not str(consent.get(key) or "").strip()]
    if missing:
        raise SystemExit("consent incomplete: %s" % ", ".join(missing))
    if consent.get("acceptance") != "ACCEPTED":
        raise SystemExit("acceptance must be ACCEPTED, got %r"
                         % consent.get("acceptance"))
    if not args.apply:
        print("ready to promote %s with consent %s"
              % (args.case, consent["consent_ref"]))
        return
    target = PRIVATE / "real-authorized" / args.case
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)
    (target / "consent.json").write_text(
        json.dumps(consent, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    case_path = target / "case.json"
    case = json.loads(case_path.read_text(encoding="utf-8"))
    case["input_class"] = "real_authorized"
    case["authorization_refs"] = [consent["consent_ref"]]
    case["consent_ref"] = consent["consent_ref"]
    case_path.write_text(json.dumps(case, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    print("promoted to %s" % target)


if __name__ == "__main__":
    main()
