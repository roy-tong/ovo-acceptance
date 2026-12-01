# Changelog

## 0.6.2 — 2026-12-01

### Added

- Agent E2E records can bind a release, task class, preregistration, observed cost, major errors, second-task link and evidence-backed R&D failure attribution. Folovo uses the same run contract. Experience summaries count the eight R&D attribution categories separately from the existing experience failure taxonomy. These optional records do not upgrade L1 results to L2/L3/L4 or fill unknown cost and human-time values.

### Verification

- 313 tests, 464 Python/Rust conformance vectors, acceptance-bundle validation and a non-editable 0.6.2 wheel install pass. These are L1/release checks, not new L3/L4 evidence.

## 0.6.1 — 2026-12-01

### Fixed

- Install the current package before the release workflow's open-source document smoke. The 0.6.0 tag remains immutable; its failed backend job is retained, and 0.6.1 is the release replacement. Runtime behavior is unchanged.

## 0.6.0 — 2026-12-01

### Added

- **Executable shared capabilities.** MarkItDown, Docling and Trafilatura adapters now execute real DOCX/PDF/HTML parsing; binary files are no longer read as UTF-8 before backend selection. Bounded web/RSS/JSON acquisition produces provenance records and is consumed by product runtimes.
- **Runtime-aware execution selection.** Products keep rank precedence while execution mode filters installation, authorization, platform allowance, health and receipt reliability. Planning candidates remain distinct from executable routes.
- **Host capability states and My Voice modules.** Folovo joins the compatibility matrix; capabilities separate declared/available/authorized/proven. My Voice loads four independently versioned modules from `manifest.json`, not filename guesses.

### Fixed

- An attempted override of a non-overridable official rule leaves the original rule in `applied` and records the conflict separately.

### Verification

- 318 tests and installed-wheel validation pass; release CI executes real DOCX/PDF/HTML through the optional backends. Shared execution does not grant platform permission or prove business outcomes.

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
