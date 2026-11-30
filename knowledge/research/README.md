# Research source registry

Owner: **Askovo**. Contributors: **Folovo**, **Growovo**. Family schema: `ovo.source-registry/1`.

`registry.json` records what may be collected, with which access mode, under which terms, and which product uses it. It is a reviewed table, not a collector.

- **Askovo (24)**: generated from `skills/askovo/assets/platform-catalog.json`; access modes, bulk capability, limits, bias and decision are preserved.
- **Folovo (6)**: AIHOT, AI News Radar, AIHOT daily archive, RSS, arXiv, Hacker News; content collection sources, not canonical evidence.
- **Growovo (5)**: X, Reddit, Hacker News, GitHub, LinkedIn; growth execution sources. Quotas and publishing cadence stay in Growovo.

Status:

- `supported` — may be used within its terms and study-specific review.
- `limited` — usable only with the stated limits.
- `historical_only` — historical dataset only, not a live connector.
- `blocked` — kept as a reviewed negative example; do not enable.

The generator never flips a blocked entry to supported:

```bash
python3 scripts/build_research_registry.py \
  --askovo ../Askovo \
  --out knowledge/research/registry.json
python3 -m ovo_content research validate
```

A product reference means "this product uses this source", not "this source is canonical evidence". Evidence review and human acceptance remain in the owning product.
