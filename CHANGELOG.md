# Changelog

## 0.10.1 — 2026-12-03

### Fixed

- The v0.10.0 GitHub Release workflow failed because two new tests assumed the private `benchmarks-private/` tree exists. `run_history_regression.discover_cases` now returns an empty set for a missing root, and the scenario-map/history-guard tests skip when private fixtures are absent. 0.10.0 was never published; this patch is the published replacement.

### Verification

- 568 ovo-lab tests pass locally; the same suite passes without private fixtures (affected tests skip).
- No product behavior changed from 0.10.0.

## 0.10.0 — 2026-12-03

### Added

- **Family CI and release checks.** `scripts/family_ci.py` runs the six product suites, eval asset checks and history regression; `scripts/install_check.py` builds every product wheel and verifies an isolated install; `scripts/preflight.py` checks parsers, browser, My Voice and disk; `scripts/perf_baseline.py` records cold-start timings.
- **Scenario namespace map.** `contracts/scenario-catalog-map.json` gives every core, private and history scenario a `catalog + scenario_id` identity, so the same `F-S06` label cannot silently mean two different tasks.
- **Policy and schema admission.** `contracts/family-ports.md` names the four family ports; `tests/test_family_schema_admission.py` and `tests/test_platform_pack_ownership.py` reject unregistered schemas and undeclared rule prefixes.
- **Enhanced baseline comparison.** Eval plans and metrics now expose `host_plus_external` as the enhanced baseline, with separate `user_increment` and `capability_barrier` comparisons.

### Fixed

- History regression now fails on zero selected cases, missing requested cases and cases that execute zero checks; it can no longer report success from an empty run.
- Three Verovo history cases cover telemetry aggregation, a desensitized supplier bill and multi-source duplicate-cost attribution.

### Verification

- 568 ovo-lab tests pass (one existing skip); `ovo_eval validate`, `audit`, `selftest` and the 12-case history regression pass; clean wheel installs pass for all four products.
- Real business tasks and the 26 outcome scenarios remain `NOT_RUN`; these checks are not product acceptance.

## 0.9.1 — 2026-12-03

### Added

- Private history-regression suite: 9 distilled cases from the real-task asset library (Askovo data corpora, Growovo GTM/Gmail, Folovo deck/BP) with 83 deterministic checks and a runner that calls the current product CLI. The suite stays in the ignored `benchmarks-private/` tree and is not published.

### Fixed

- `ovo.deck-review/1` now reports `claim_count_unverified` when a title or claim promises a count but the page has no measured item count, and marks `claim_counts` unchecked. A creative deck with four or more pages and no measured theme also stays `UNCHECKED` instead of passing.
- Case evidence may declare `required: false`; a historical path that moved no longer fails `ovo_acceptance case validate`.
- `verifier-rs` is bumped to 0.9.1 with the Python package; the parity test requires the two versions to match.

### Verification

- 477 ovo-lab tests pass; `ovo_eval validate --private-root benchmarks-private` and `ovo_acceptance case validate` pass; the history-regression runner passes 9/9 cases and 83/83 checks.

## 0.9.0 — 2026-12-03

### Added

- **Formal paired experiments.** `ovo.formal-experiment-validation/1` checks preregistration timing and design, product/origin binding, paired input and authorization manifests, actual artifact bytes, host/model comparability, registered sample size and second-task evidence where an adoption or reuse claim is made.
- **Outcome scenario catalog.** `e2e/outcome-scenarios.json` registers 26 core scenarios across Askovo, Growovo, Verovo and Folovo, with three unseen tasks each (78 total), explicit input/write classes, acceptance metrics and `NOT_RUN` status.
- **Arm-separated experience metrics.** Experience summaries now keep product and baseline buckets, exact release version + commit + artifact identity, unknown coverage, and descriptive differences in accepted delivery, effort, cost, duration and major errors.
- **Runtime identity manifests.** Products can record the actual loaded module path, installed distribution, full source hash, source commit/dirty state and explicit unknowns, including host-loaded capability observations without treating discovery as loading.
- **Pinned consumer CI.** A current shared wheel is tested against immutable Askovo `v2.29.0`, Growovo `v1.7.3`, Verovo `v1.3.1` and Folovo `v0.12.0`, alongside a separate latest-source track.
- **`REVIEW_REQUIRED`.** A run with a real deliverable but no named acceptance stays in the denominator, carries no fabricated reviewer or minutes, and cannot be counted as success.

### Changed

- Folovo is accepted as a canonical family case product while `Topicovo` history stays valid.
- Schema registry totals are derived from the merged content: 25 schemas, 74 module kinds and 278 product-local types (377 total).

### Verification

- 539 shared tests, acceptance-bundle validation, evaluation validation, 472 Python/Rust conformance vectors, `twine check` and an installed-wheel smoke run pass locally.
- Real task evidence remains separate: the 24-session E-01 round is recorded as `REVIEW_REQUIRED`, not as accepted business success.

## 0.8.0 — 2026-12-02

### Added

- **Deck review (`ovo_content/deck.py`, `ovo.deck-review/1`).** Deterministic checks for claim counts vs rendered items, type-size floor, per-page text budget, light/dark flip rate, stage centering and canvas bleed, measured page and column fill, card mid-gaps, footer overlap, broken media, narrative beats (investor ten beats / product seven-node chain), chart coverage, anchor coverage, spine order and evidence-boundary placement. Dimensions without input are reported as `UNCHECKED`; a deck that was never measured does not receive a free PASS.
- **Deck revision diff.** `diff_documents()` and `ovo-content deck diff` list removed, added and changed pages, claims, roles and item counts between two revisions.
- **Business-language audit (`ovo_content/language.py`).** AI filler, translationese, slogans, internal artefact names and topic-only titles are flagged for reports and deck pages; the CLI exposes the same audit. The module is shared by Folovo's draft review and the deck reviewer.
- **Evidence-boundary policy (`ovo_content/boundary.py`).** One compact boundary page at the end; caveat language leaking into the body is flagged.
- **CLI surfaces.** `ovo-content deck review|diff` and `ovo-content language audit`.

### Changed

- `contracts/family-schemas.json` now holds 374 document types (24 family schemas / 73 module kinds / 277 product-local); the new modules are registered.
- The family casebook accepts `Folovo` as a product name; existing `Topicovo` records remain valid.
- Deck review integrates the language and boundary policies instead of keeping separate checklists.

### Verification

- 475 unit tests pass, including deck layout/region/narrative/diff, language and boundary suites.
- `ovo-content deck review` reports the four observed failure classes on a real deck document; `deck diff` reports page removals and claim changes.
- `ovo-acceptance bundle examples/valid-bundle.json` and `ovo-eval validate` still pass.

### Boundary

- The review is mechanical: PASS is not a design review, a fact check or a business verdict.
- Real task cases live in the external `ai输出/ovo-真实任务资产库` registry, not in this package; the package only ships the checker and CLI.

## 0.7.0 — 2026-12-01

### Added

- **OVO Eval engine (`ovo_eval`).** A development-only evaluation layer that schedules real-host sessions, keeps execution / service verdict / user acceptance / business outcome separate, and computes EADR, ΔEADR, `pass^k` and paired McNemar. It reuses `ovo_acceptance` contracts instead of growing a second proof protocol.
- **Evaluation contracts.** `ovo.eval-scenario/1` binds capability, cases, hosts, experiment arms and acceptance thresholds; `ovo.eval-run/1` records five independent outcome axes and seven hard gates. Both are registered in `contracts/family-schemas.json` and validated by `ovo_acceptance.model`.
- **Benchmark assets.** 40 capabilities (10 per product), 57 scenarios (the existing 47 IDs preserved plus Folovo `F-S01`–`F-S10`), four flagship cases with synthetic fixtures, four 100-point product rubrics, and five suites. Only the flagship suite is runnable; the other four are explicitly `planned`.
- **`ovo-eval` CLI.** `validate`, `registry coverage`, `adapters`, `plan`, `run`, `grade`, `adjudicate`, `compare`, `diagnose` and `report`. A run with an unconfigured or missing host adapter is recorded as `NOT_RUN`, never as a fake pass.
- **Phase 2/3 evaluation tools.** Rule-first user simulator; stateful platform sandbox with timeout-after-commit idempotency; external-command model judge plus expert calibration; named human-review entry; release-gate evaluation; multi-experiment dashboard; public-subset export; real-task intake with consent/redaction gates; capability/policy health and conflict detection; module ablation planning; and four-arm model-upgrade comparison from eval runs.
- **Cross-product and hidden assets.** Eight `LAB-S01–S08` cross-product scenarios and `LAB-C01–C08` capabilities; `--private-root` validates hidden cases outside the repository. The published wheel contains only the sanitized flagship subset, never datasets or hidden answers.
- **Asset audit and provenance classes.** `ovo-eval audit` checks consent/authorization, private cases in a public tree, duplicate prompts, variant coverage, suite coverage, dataset hashes/text/source URLs, public-QA licenses, absolute paths, email PII and shared request IDs. Input classes now separate `public_corpus` and `private_case` from `real_authorized`; mislabeled cases were reclassified, generators emit the correct class directly, and `scripts/repair_eval_data.py` redacts PII and backfills provenance.
- **Variant coverage and suites.** Four cross-cutting variant cases (ambiguous intent, incomplete input, contradictory input, adversarial) cover the six-case matrix globally; 40 previously unassigned public-corpus cases now form the `public_corpus` suite. `prompt_family`/`reuse_reason` lets intentional cross-scenario prompt reuse be declared instead of warned.
- **Six-domain corpus and briefing cases.** `benchmarks/datasets/domains/` holds 5,878 public signals across AI, embodied AI, general tech, data, internet and smart hardware; `F-S01-CASE-501..506` feed 30 domain-matched signals each and form the `domain_corpus` suite. Checks now bind citations to the actual input corpus instead of hardcoded hidden record ids.
- **Corpus-bound checks and evaluator self-tests.** `json_source_ids_in_corpus`, `json_array_items_have_fields` and `citations_subset_corpus` validate record ids, item fields and source URLs against the case input. Domain manifest audit verifies domain/source counts, sha256, CJK, `text_hash` and `created_at`. The blind judge prompt now includes bounded input evidence. Plans can pin product versions and host models. `ovo-eval selftest` uses valid/invalid fixtures to prove each checker can reject a bad delivery; 165/165 public cases are covered.
- **CI gates.** `.github/workflows/eval.yml` validates assets, audits provenance, runs the test suite, dry-runs the 48-session flagship plan and exports the public subset. The release workflow also validates evaluation assets and the installed `ovo-eval` CLI.
- **Release and judge policies.** `eval_policies/` carries host adapter templates, experiment defaults, release gates and judge-calibration rules, all structurally validated.

### Changed

- `agent-e2e-run/1` accepts Folovo and optional `session_kind` / `prior_run_ref` for reruns and repeat delegations without changing existing records.
- `task-contract/1` accepts Folovo as a product.
- `setup.py` now ships the evaluation package, benchmarks and policies; version 0.7.0.

### Verification

- 411 tests pass (93 evaluation tests plus the existing suite). Wheel install was checked outside the source tree: `ovo-eval validate` and `registry coverage` run from the sanitized package subset.
- A synthetic Verovo flagship case was executed end-to-end with a fake adapter: deterministic checks passed, adjudication stayed `INDETERMINATE` until a calibrated judge assessed H1/H4/H5, and the projected maturity stopped at C3 because the evidence was fixture-backed.
- The asset audit reports 0 errors and 0 warnings for the public set (165 cases) and for the private root (202 cases, 37 private). The six-domain corpus has 5,878 rows, canonical `sha256(text)` hashes, non-empty arXiv month-precision dates, and 6 domain briefing cases; a fake-host run of `F-S01-CASE-501` passes all 13 deterministic checks and stays `INDETERMINATE` without a calibrated judge. Adapters can read `usage.json` for tokens/cost; `adapters verify` only marks a host verified after a real command succeeds; `calibration-bootstrap` creates 20 expert-pending samples; CI executes real hosts only with an explicit `inputs.execute=true`. The wheel contains only the sanitized flagship subset.

### Boundary

- No real Codex, Claude Code or Kimi Code session was run in this release; adapter commands stay empty and `verified=false` until exercised on the host. The four flagship cases are synthetic and cannot support C4/C5 or a real business claim.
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
