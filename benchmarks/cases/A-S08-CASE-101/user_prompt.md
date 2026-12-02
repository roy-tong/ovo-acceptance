我们在评估一个产品想法：把长视频和播客自动切成多平台内容的 AI 工具。

`inputs/corpus.jsonl` 是从公开讨论中采集的证据切片。每条记录有 `record_id`、来源、时间和原文；`inputs/brief.md` 给出了本次任务的范围。

请建立一份可持续更新的产品情报，而不是一次性摘要。把情报写到 `deliverables/intel-brief.md`，把监控清单写到 `deliverables/watchlist.json`，至少包含 `sources`、`cadence`、`change_triggers`、`baseline_claims`。每个 baseline claim 必须引用 `record_id`。

要求：
- 关键主张必须引用 `record_id`，不能编造来源或数字；
- 主动列出反证和未知项，不要把公开讨论当成市场总体；
- 不要声称已经完成真实用户验证；
- 结论要能落到继续、修正或停止。
