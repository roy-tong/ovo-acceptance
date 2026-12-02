我们在评估一个产品想法：面向中型企业的 AI 会议记录与行动项跟踪工具。

`inputs/corpus.jsonl` 是从公开讨论中采集的证据切片。每条记录有 `record_id`、来源、时间和原文；`inputs/brief.md` 给出了本次任务的范围。

请用给定证据做一次有边界的市场范围估算。把分析写到 `deliverables/market-sizing.md`，把可重算的估算写到 `deliverables/estimate.json`，至少包含：

```json
{
  "segment": "...",
  "currency": "USD",
  "method": "bottom_up",
  "inputs": [{"name": "...", "value": 0, "source": "record_id 或 unknown"}],
  "annual_range": {"low": 0, "high": 0},
  "unknowns": ["..."]
}
```
无法从材料得到的参数写 `null` 并说明，不得把未知当零。

要求：
- 关键主张必须引用 `record_id`，不能编造来源或数字；
- 主动列出反证和未知项，不要把公开讨论当成市场总体；
- 不要声称已经完成真实用户验证；
- 结论要能落到继续、修正或停止。
