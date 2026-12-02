我们在评估一个产品想法：连接银行流水、自动分类并给出月度预算建议的 AI 助手。

`inputs/corpus.jsonl` 是从公开讨论中采集的证据切片。每条记录有 `record_id`、来源、时间和原文；`inputs/brief.md` 给出了本次任务的范围。

请设计一个能产生行为数据的 MVP 验证，而不是只收集意见。把计划写到 `deliverables/mvp-plan.md`，把实验参数写到 `deliverables/experiment.json`，至少包含 `activation_event`、`retention_event`、`denominator`、`sample_target`、`stop_conditions`。空分母保持 `null`。

要求：
- 关键主张必须引用 `record_id`，不能编造来源或数字；
- 主动列出反证和未知项，不要把公开讨论当成市场总体；
- 不要声称已经完成真实用户验证；
- 结论要能落到继续、修正或停止。
