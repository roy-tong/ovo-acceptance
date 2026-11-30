# Divergences from the Python verifier

Every difference between this Rust implementation and `ovo_acceptance` is
recorded here, with the reason and whether conformance vectors cover it. The
short version: the Rust verifier answers where Python crashes, prefers the
installed Python's timestamp semantics over a newer one, and lets the JSON
parser's own error wording differ — nothing else.

`conformance/generate.py` records what Python says for 464 inputs and
`cargo test` replays them. A divergence below is either recorded in a vector
(the test asserts the documented behaviour) or reported as an uncovered gap.

## 1. Python raises where Rust returns a verdict

`model._deliverable_status` does:

```python
escalation = escalations[deliverable_id][0] if ... else None
decision = escalation.get("decision")      # AttributeError when escalation is None
```

When a bundle carries an acceptance record whose `verdict` is none of `PASS`,
`NOT_APPLICABLE`, `FAIL`, `UNPROVEN`, and no escalation exists for that
deliverable, Python raises `AttributeError: 'NoneType' object has no attribute
'get'`. The CLI prints a traceback and exits 1; the document was never judged.

This is a real bug in the Python verifier, reachable from a single-field change
to an otherwise valid bundle — `conformance/vectors.jsonl` contains it as
`bundle-unknown-verdict` with `python_error` set.

Rust returns `BLOCKED`: a record the verifier cannot classify has not been
accepted, and the bundle is not proven. The vectors assert that Rust answers
with a verdict instead of panicking.

Not fixed in Python here: changing the Python verifier's behaviour is a separate
decision, and doing it inside this port would move the target the port is
measured against. The one-line fix is `escalation = escalation or {}`.

## 2. JSON syntax-error wording

A malformed document produces `INVALID_JSON` (or `INVALID_TRACE` for a bad
trace line). Both implementations report the same `code` and `path` and the
same packager wording, but the parser's half of the message is the parser's:

| | |
| --- | --- |
| CPython | `Expecting property name enclosed in double quotes: line 1 column 2 (char 1)` |
| serde_json | `key must be a string at line 1 column 2` |

Reproducing CPython's message text would mean porting `json`'s error strings,
which carry no protocol meaning. Both sides therefore replace the parser's half
of such a message with `<parse-error>`.

The rule is written once, in [`normalise.rs`](normalise.rs), and applied by both
tests — the core test to the findings it compares, the CLI test to stdout. The
same rule is mirrored in `generate.py`, so recording and replaying cannot drift
apart. It has two arms, because the packager wraps the parser differently:

| finding | Python's message | normalised |
| --- | --- | --- |
| `INVALID_JSON` | `<path> is not valid JSON: <parser>` | `<path> is not valid JSON: <parse-error>` |
| `INVALID_TRACE` (syntax) | `<parser>` | `<parse-error>` |
| `INVALID_TRACE` (unreadable) | `[Errno 2] No such file or directory: '...'` | unchanged — see 5 |

Rule: everything the packager itself wrote survives; only the parser's own text
is replaced, whether that is the tail of a longer message or the whole thing.
The vectors therefore still pin the code, the path, the finding's position in
the list, and every byte of wording the verifier chooses.

## 3. Timestamps follow CPython 3.9, not 3.11

`model._parse_instant` uses `datetime.fromisoformat`, whose acceptance of
fractional seconds changed after 3.10:

| fractional digits | 3.9 / 3.10 | 3.11+ |
| --- | --- | --- |
| 0, 3, 6 | parsed | parsed |
| 1, 2, 4, 5, 7+ | `ValueError` → no instant → ordering rules stay silent | parsed, truncated to microseconds |

This package runs on Python 3.9 (verified on the machine that recorded the
vectors: `Python 3.9.6`). The Rust port implements 3.9: a fraction of any length
other than 3 or 6 yields no instant, so no ordering finding. `Z` is accepted
because `_parse_instant` rewrites it to `+00:00` before parsing.

Consequence worth knowing: on a Python 3.11+ interpreter the Python verifier is
*stricter* about ordering than this implementation, because it can read
timestamps this port declines to read. If the package ever raises its
`requires-python`, this decision must be revisited and the two vectors
`bundle-time-fraction-three-digits` / `bundle-time-fraction-one-digit`
re-recorded.

## 4. Paths in findings: absolute on disk, relative in the browser

`proof.py` reports `str(path)` for a document it could not read, which is
absolute because `_safe_path` resolves against the bundle root. The Rust CLI
matches that, because it is the same program reading the same files.

The wasm module has no filesystem: bundles arrive as a map of
`{relative path: text}`. Its findings therefore name paths relative to the
bundle root (`bundle.json`, `artifacts/brief.md`). This is the only observable
difference between the CLI and the browser, and it is a property of the input,
not of the rules.

`conformance/generate.py` strips the temporary directory from recorded output
for exactly this reason: the vectors compare against the relative form, which is
what both the in-memory core and the browser produce.

## 5. Trace read errors are reproduced, not approximated

`proof.py` reads `trace.jsonl` with `read_text()` rather than `load_json`, so a
missing trace file surfaces the operating system's message:

```
[Errno 2] No such file or directory: 'trace.jsonl'
```

That text reaches stdout, so the Rust port reproduces it verbatim rather than
inventing a cleaner message. Only the wording of a *syntax* error inside the
trace follows rule 2.

## Not a divergence: `str(None)`

Python's `str(None)` is `"None"`, and `py::as_str` returns `"None"` to match.
Most call sites want `str(value or "")` and go through `py::str_or_empty`, which
checks truthiness first and so never sees a null. Both are covered by unit tests
in `crates/ovo-verify-core/src/py.rs`.

## Coverage

`python3 conformance/generate.py --coverage` reports which error codes the
vectors exercise: **86 of 88** as of the current file.

The two the extractor names but nothing produces — `ACCEPTANCE_...` and `PASS` —
are artefacts of how that report finds codes, not rules: the first is the
`"ACCEPTANCE_" + code` prefix the proof bundle puts on every acceptance finding,
and the second is a status word that happens to sit in the same source position
an error code would. Every code `model.py` can actually raise has a recorded
Python answer behind it.

The rules the random mutation families cannot reach — two fields that must
disagree, or a *valid* value in one field so a second rule is not pre-empted by a
format error — are written out one per rule in `targeted_vectors()`, which is why
that function is long and boring.

One family worth naming: the five check verdicts. `proof-check-{pass,fail,
unchecked,indeterminate,expired}` each set a single check's `status` and record
what the bundle verdict becomes — PASS, FAIL, BLOCKED, BLOCKED, EXPIRED. Without
them the two collapsing states were indistinguishable: a mutation that turned
`INDETERMINATE` into `UNCHECKED` would have changed nothing any other vector
looked at.
