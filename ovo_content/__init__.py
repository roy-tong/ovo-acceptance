"""OVO shared content knowledge layer.

Contracts, platform knowledge, voice profiles and content artifacts. The layer
is data-first: importing it does not read the network, call a model or mutate a
product workspace.
"""

from __future__ import annotations

from .artifacts import artifact_digest, require_artifact, summary, validate_artifact
from .boundary import (POLICY as BOUNDARY_POLICY, audit_text as audit_boundary_text,
                       find_boundary_block, review_pages as review_boundary_pages)
from .language import (POLICY as LANGUAGE_POLICY, audit_text as audit_business_language,
                       business_contract, review_pages as review_page_language)
from .contracts import (CONTENT_ARTIFACT_SCHEMA, EFFECTIVE_CONTENT_POLICY_SCHEMA,
                        PLATFORM_PACK_SCHEMA, PLATFORM_RULE_SCHEMA,
                        SOURCE_REGISTRY_SCHEMA, VOICE_PROFILE_SCHEMA)
from .deck import (BOUNDARY as DECK_REVIEW_BOUNDARY, SCHEMA as DECK_REVIEW_SCHEMA,
                   claim_count, review as review_deck, type_floor,
                   validate_document as validate_deck_document)
from .platforms import diff, iter_rules, load_pack, pack_digest, select, stats, validate_pack
from .policy import compile_policy
from .research import coverage, load_registry, validate_registry
from .voice import describe, load_local_profile, load_profile, profile_digest, validate_profile

__version__ = "0.3.0"

__all__ = [
    "CONTENT_ARTIFACT_SCHEMA", "EFFECTIVE_CONTENT_POLICY_SCHEMA",
    "PLATFORM_PACK_SCHEMA", "PLATFORM_RULE_SCHEMA", "SOURCE_REGISTRY_SCHEMA",
    "VOICE_PROFILE_SCHEMA",
    "load_pack", "iter_rules", "pack_digest", "select", "stats", "validate_pack", "diff",
    "compile_policy",
    "load_profile", "load_local_profile", "profile_digest", "validate_profile", "describe",
    "validate_artifact", "require_artifact", "artifact_digest", "summary",
    "load_registry", "validate_registry", "coverage",
    "DECK_REVIEW_SCHEMA", "DECK_REVIEW_BOUNDARY", "review_deck",
    "validate_deck_document", "claim_count", "type_floor",
    "BOUNDARY_POLICY", "audit_boundary_text", "find_boundary_block",
    "review_boundary_pages",
    "LANGUAGE_POLICY", "audit_business_language", "business_contract",
    "review_page_language",
]
