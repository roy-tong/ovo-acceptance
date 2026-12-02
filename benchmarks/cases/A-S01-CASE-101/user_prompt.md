我们在评估一个产品想法：一个自动核验 AI 工具账单、按任务归集成本并识别重复计费的产品。

`inputs/corpus.jsonl` 是从公开讨论中采集的证据切片。每条记录有 `record_id`、来源、时间和原文；`inputs/brief.md` 给出了本次任务的范围。

请判断这个想法有没有真实需求、值不值得投入。把研究简报写到 `deliverables/research-brief.md`，把机器可读判断写到 `deliverables/findings.json`，格式如下：

```json
{
  "evidence_scope": "public_corpus",
  "key_findings": [{"claim": "...", "evidence_refs": ["hn:..."]}],
  "counter_evidence": [{"claim": "...", "evidence_refs": ["..."]}],
  "unknowns": ["..."],
  "recommendation": "continue|revise|stop",
  "next_validation": [{"action": "...", "success_signal": "...", "stop_condition": "..."}]
}
```

要求：
- 关键主张必须引用 `record_id`，不能编造来源或数字；
- 主动列出反证和未知项，不要把公开讨论当成市场总体；
- 不要声称已经完成真实用户验证；
- 结论要能落到继续、修正或停止。
