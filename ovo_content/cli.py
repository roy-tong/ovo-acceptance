"""Command line for the shared content layer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

from . import artifacts, platforms, policy, research, schema, voice
from .contracts import (CONTENT_ARTIFACT_SCHEMA, EFFECTIVE_CONTENT_POLICY_SCHEMA,
                        PLATFORM_PACK_SCHEMA, PLATFORM_RULE_SCHEMA, SCHEMA_FILES,
                        SOURCE_REGISTRY_SCHEMA, VOICE_PROFILE_SCHEMA)


def _print(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))


def _load_json(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _cmd_platforms(args: argparse.Namespace) -> int:
    pack = platforms.load_pack(args.pack)
    if args.action == "list":
        _print(platforms.stats(pack))
        return 0
    if args.action == "validate":
        errors = platforms.validate_pack(pack)
        _print({"ok": not errors, "errors": errors, "digest": platforms.pack_digest(pack)})
        return 0 if not errors else 1
    if args.action == "diff":
        _print(platforms.diff(pack))
        return 0
    if args.action == "show":
        if args.platform not in pack["platforms"]:
            print("unknown platform: %s" % args.platform, file=sys.stderr)
            return 2
        _print({"platform": args.platform,
                "rules": pack["platforms"][args.platform]["rules"],
                "sources": pack["platforms"][args.platform]["sources"]})
        return 0
    raise SystemExit(2)


def _cmd_pack(args: argparse.Namespace) -> int:
    pack = platforms.load_pack(args.pack)
    _print({"digest": platforms.pack_digest(pack), "stats": platforms.stats(pack)})
    return 0


def _cmd_policy(args: argparse.Namespace) -> int:
    pack = platforms.load_pack(args.pack)
    request = _load_json(args.request)
    profile = _load_json(args.profile) if args.profile else None
    business = _load_json(args.business) if args.business else {}
    record = policy.compile_policy(request, pack, profile=profile, business=business)
    if args.validate:
        errors = schema.validate(record, EFFECTIVE_CONTENT_POLICY_SCHEMA)
        record = dict(record, validation={"ok": not errors, "errors": errors})
    _print(record)
    return 0


def _cmd_voice(args: argparse.Namespace) -> int:
    profile = voice.load_profile(args.file)
    errors = voice.validate_profile(profile)
    if errors:
        _print({"ok": False, "errors": errors})
        return 1
    _print({"ok": True, "profile": voice.describe(profile)})
    return 0


def _cmd_artifact(args: argparse.Namespace) -> int:
    doc = _load_json(args.file)
    errors = artifacts.validate_artifact(doc)
    _print({"ok": not errors, "errors": errors,
            "summary": artifacts.summary(doc) if not errors else None})
    return 0 if not errors else 1


def _cmd_research(args: argparse.Namespace) -> int:
    doc = research.load_registry(args.registry)
    if args.action == "validate":
        errors = research.validate_registry(doc)
        _print({"ok": not errors, "errors": errors, "digest": research.digest(doc)})
        return 0 if not errors else 1
    if args.action == "list":
        _print({"owner": doc.get("owner"), "count": len(doc["sources"]),
                "sources": [{"source_id": item["source_id"], "status": item["status"],
                             "product_refs": item["product_refs"]}
                            for item in doc["sources"]]})
        return 0
    if args.action == "coverage":
        _print({"product": args.product,
                "sources": [item["source_id"] for item in research.coverage(doc, args.product)]})
        return 0
    raise SystemExit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ovo-content")
    sub = parser.add_subparsers(dest="command", required=True)

    platforms_cmd = sub.add_parser("platforms")
    platforms_sub = platforms_cmd.add_subparsers(dest="action", required=True)
    for action in ("list", "validate", "diff"):
        item = platforms_sub.add_parser(action)
        item.add_argument("--pack", default=None)
    show = platforms_sub.add_parser("show")
    show.add_argument("platform")
    show.add_argument("--pack", default=None)

    pack_cmd = sub.add_parser("pack")
    pack_sub = pack_cmd.add_subparsers(dest="action", required=True)
    digest = pack_sub.add_parser("digest")
    digest.add_argument("--pack", default=None)

    policy_cmd = sub.add_parser("policy")
    policy_sub = policy_cmd.add_subparsers(dest="action", required=True)
    compile_cmd = policy_sub.add_parser("compile")
    compile_cmd.add_argument("--request", required=True)
    compile_cmd.add_argument("--profile", default=None)
    compile_cmd.add_argument("--business", default=None)
    compile_cmd.add_argument("--pack", default=None)
    compile_cmd.add_argument("--validate", action="store_true")

    voice_cmd = sub.add_parser("voice")
    voice_sub = voice_cmd.add_subparsers(dest="action", required=True)
    voice_validate = voice_sub.add_parser("validate")
    voice_validate.add_argument("file")

    artifact_cmd = sub.add_parser("artifact")
    artifact_sub = artifact_cmd.add_subparsers(dest="action", required=True)
    artifact_validate = artifact_sub.add_parser("validate")
    artifact_validate.add_argument("file")

    research_cmd = sub.add_parser("research")
    research_sub = research_cmd.add_subparsers(dest="action", required=True)
    for action in ("validate", "list"):
        item = research_sub.add_parser(action)
        item.add_argument("--registry", default=None)
    coverage_cmd = research_sub.add_parser("coverage")
    coverage_cmd.add_argument("product", choices=("askovo", "folovo", "growovo", "verovo"))
    coverage_cmd.add_argument("--registry", default=None)

    schema_cmd = sub.add_parser("schema")
    schema_sub = schema_cmd.add_subparsers(dest="action", required=True)
    schema_show = schema_sub.add_parser("show")
    schema_show.add_argument("uri", choices=sorted(SCHEMA_FILES))
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "platforms":
        return _cmd_platforms(args)
    if args.command == "pack":
        return _cmd_pack(args)
    if args.command == "policy":
        return _cmd_policy(args)
    if args.command == "voice":
        return _cmd_voice(args)
    if args.command == "artifact":
        return _cmd_artifact(args)
    if args.command == "research":
        return _cmd_research(args)
    if args.command == "schema":
        _print(schema.load_schema(args.uri))
        return 0
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
