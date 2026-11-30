# Platform knowledge pack — first slice

Owner: **Folovo**. Contributor: **Growovo** (growth-side sources). Family validation: `ovo_content.platforms`.

The first slice covers **X / 小红书 / 公众号**. Other platforms stay `pending` in `registry.json` until a real task needs them; they are not silently copied.

## Rule shape

Each rule is `ovo.platform-rule/1`:

```json
{
  "rule_id": "growovo.xiaohongshu.limit.body",
  "platform": "xiaohongshu",
  "artifact_type": "any",
  "intent": ["product_adoption"],
  "scope": "content",
  "kind": "editorial_default",
  "value": {"min": 300, "max": 700},
  "source_refs": ["growovo:docs/playbooks/国内/xiaohongshu.md#§3 官方规矩"],
  "evidence_status": "pending_revalidation",
  "overridable": true,
  "official_limit": false,
  "review_after": "2027-02-28"
}
```

`kind` is one of `hard` / `official` / `editorial_default` / `growth_heuristic` / `experimental` / `historical`. `official_limit: true` means a verified technical or legal ceiling; everything else is a default and must say so.

## Why 300–700 and 300–900 both exist

- Growovo's 300–700 is an `editorial_default` for `product_adoption`, sourced from its Xiaohongshu playbook.
- Folovo's 300–900 is an `editorial_default` for `editorial_insight`, sourced from `folovo/platforms.py`, marked `unverified`.

They are not merged. `ovo_content platforms diff` reports the pair as `scope_diff`; `ovo_content.policy` selects by intent. A user request can override either default; neither can override a `hard` rule.

## Update process

```bash
python3 scripts/build_platform_pack.py \
  --growovo ../Growovo/代码仓库/Growovo \
  --folovo ../Folovo \
  --out knowledge/platforms
python3 -m ovo_content platforms validate
python3 -m ovo_content platforms diff
```

The generator never edits product repositories. It reads their current configs, writes the pack, and emits `diff-20261130.md`. Re-run it when a product changes a rule; review the diff before committing.

## Excluded on purpose

- **Execution**: account quotas, cadence, readback, failure recovery — Growovo.
- **Growth**: cold start, monetization thresholds, growth heuristics — Growovo.
- **Audience**: task input, not platform knowledge.
- **Examples / experience**: `historical` or `experimental` at most; no unlicensed samples.
