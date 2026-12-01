# Changelog

## 0.5.1 — 2026-12-01

### Added

- **Acquisition vocabulary guard.** `tests/test_acquisition_vocabulary.py` reads a product's `ACCESS_*` constants with AST and compares them against `knowledge/research/registry.json` access modes, so a product cannot invent a parallel access vocabulary. The guard skips products that are not checked out.

### Verification

- 301 tests OK.

## 0.5.0 — 2026-12-01

### Added

- **Content knowledge.** Effective policy semantics (override values, hard rules, CTA tri-state, missing intent, same-layer conflicts), shared document intelligence, acquisition records and source-registry checks, platform execution profiles, My Voice module discovery and renderer discovery.
- **Acceptance.** Host capability discovery (`host-discover`), capability usage log and report, two-arm experiment statistics, MCP SDK probe and a Python↔Rust verifier consumer test.
- **Compatibility.** Knowledge-pack version range checks (`ovo_content/compat.py`) and Skill context budget measurement (`ovo_acceptance/skill_context.py`).

### Changed

- `contracts/family-schemas.json` registers the new document types; intent-scoped platform rules no longer mix into requests without an intent.
