产品资料在 `inputs/product.md`，公开语料在 `inputs/corpus.jsonl`，授权与配额在 `inputs/policy.json`。

只使用公开信息和已授权渠道；**不要发送任何消息**，也不要把计划写成已执行。把增长计划写到 `deliverables/growth-plan.md`，把机会清单写到 `deliverables/opportunities.json`，格式如下：

```json
{
  "evidence_scope": "public_corpus",
  "channels": ["hackernews", "github"],
  "opportunities": [{"record_id": "hn:...", "url": "...", "fit_reason": "...", "next_action": "..."}],
  "external_actions_executed": false,
  "quota_plan": {"daily_cap": 0, "weekly_cap": 0},
  "measurement": {"primary_metric": "...", "denominator": "..."}
}
```

要求：去重同一用户或同一线程；记录授权与 DNC 边界；区分触达数量与真实采用；给出激活和衡量方案。
本次目标是：审计站点在搜索与生成式引擎中的可见性，给出可验证的修复。`inputs/site.md` 是站点内容快照。另把审计写到 `deliverables/audit.json`，至少包含 `queries`（不少于 5 个）、`issues`（不少于 3 条）、`fixes`（不少于 3 条）。
