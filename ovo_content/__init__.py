"""OVO shared content knowledge layer.

Contracts, platform knowledge, voice profiles and content artifacts. The layer
is data-first: importing it does not read the network, call a model or mutate a
product workspace.
"""

from __future__ import annotations

from .artifacts import artifact_digest, require_artifact, summary, validate_artifact
from .contracts import (CONTENT_ARTIFACT_SCHEMA, EFFECTIVE_CONTENT_POLICY_SCHEMA,
                        PLATFORM_PACK_SCHEMA, PLATFORM_RULE_SCHEMA,
                        SOURCE_REGISTRY_SCHEMA, VOICE_PROFILE_SCHEMA)
from .platforms import diff, iter_rules, load_pack, pack_digest, select, stats, validate_pack
from .policy import compile_policy
from .research import coverage, load_registry, validate_registry
from .voice import describe, load_local_profile, load_profile, profile_digest, validate_profile

__version__ = "0.1.0"

__all__ = [
    "CONTENT_ARTIFACT_SCHEMA", "EFFECTIVE_CONTENT_POLICY_SCHEMA",
    "PLATFORM_PACK_SCHEMA", "PLATFORM_RULE_SCHEMA", "SOURCE_REGISTRY_SCHEMA",
    "VOICE_PROFILE_SCHEMA",
    "load_pack", "iter_rules", "pack_digest", "select", "stats", "validate_pack", "diff",
    "compile_policy",
    "load_profile", "load_local_profile", "profile_digest", "validate_profile", "describe",
    "validate_artifact", "require_artifact", "artifact_digest", "summary",
    "load_registry", "validate_registry", "coverage",
]
