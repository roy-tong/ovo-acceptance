"""Load and validate a local voice profile.

Profiles are user data. They live under ``~/.ovo/profiles/<id>/voice.json`` by
default and are never committed. ``profile_id`` is opaque: tests use synthetic
ids and must not copy a real person's name or samples into the repository.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from . import schema
from .contracts import VOICE_PROFILE_SCHEMA


class VoiceError(ValueError):
    pass


def canonical(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def profile_digest(profile: Dict[str, Any]) -> str:
    return "sha256:" + hashlib.sha256(canonical(profile).encode("utf-8")).hexdigest()


def validate_profile(profile: Any) -> List[str]:
    if not isinstance(profile, dict):
        return ["profile must be an object"]
    errors = ["%s: %s" % (item.get("path"), item.get("message"))
              for item in schema.validate(profile, VOICE_PROFILE_SCHEMA)]
    if errors:
        return errors
    feedback = profile.get("feedback") or {}
    for key in ("confirmed", "inferred", "accepted_examples", "rejected_examples"):
        if not isinstance(feedback.get(key), list):
            errors.append("feedback.%s must be a list" % key)
    if profile.get("schema_version") != 1:
        errors.append("schema_version must be 1 for ovo.voice-profile/1")
    return errors


def load_profile(path: Union[str, Path]) -> Dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    errors = validate_profile(payload)
    if errors:
        raise VoiceError("invalid voice profile: %s" % errors)
    return payload


def profile_home() -> Path:
    return Path(os.environ.get("OVO_PROFILE_HOME") or (Path.home() / ".ovo" / "profiles")).expanduser()


def local_profile_dir(profile_id: str) -> Path:
    if not profile_id or "/" in profile_id or "\\" in profile_id or profile_id in {".", ".."}:
        raise VoiceError("profile_id must be one opaque path segment")
    return profile_home() / profile_id


def load_local_profile(profile_id: str) -> Dict[str, Any]:
    return load_profile(local_profile_dir(profile_id) / "voice.json")


def register(profile: Optional[Dict[str, Any]], name: str) -> Dict[str, Any]:
    if not profile:
        return {}
    return dict((profile.get("registers") or {}).get(name) or {})


def preferences(profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not profile:
        return {}
    return dict(profile.get("preferences") or {})


def describe(profile: Dict[str, Any]) -> Dict[str, Any]:
    return {"profile_id": profile["profile_id"], "revision": profile["revision"],
            "schema_version": profile["schema_version"], "digest": profile_digest(profile),
            "languages": list(profile.get("languages") or [])}
