# Changelog

## 0.5.0 — 2026-12-01

### Added

- **Content knowledge.** Effective policy semantics (override values, hard rules, CTA tri-state, missing intent, same-layer conflicts), shared document intelligence, acquisition records and source-registry checks, platform execution profiles, My Voice module discovery and renderer discovery.
- **Acceptance.** Host capability discovery (`host-discover`), capability usage log and report, two-arm experiment statistics, MCP SDK probe and a Python↔Rust verifier consumer test.
- **Compatibility.** Knowledge-pack version range checks (`ovo_content/compat.py`) and Skill context budget measurement (`ovo_acceptance/skill_context.py`).

### Changed

- `contracts/family-schemas.json` registers the new document types; intent-scoped platform rules no longer mix into requests without an intent.
