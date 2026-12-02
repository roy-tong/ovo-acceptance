我们在评估一个产品想法：已有订阅制的 AI 健身训练计划产品，近三个月流失上升。

`inputs/corpus.jsonl` 是从公开讨论中采集的证据切片。每条记录有 `record_id`、来源、时间和原文；`inputs/brief.md` 给出了本次任务的范围。

请从给定反馈和讨论中定位流失原因，区分相关性、猜测和可验证假设。把诊断写到 `deliverables/churn-diagnosis.md`，把判断写到 `deliverables/findings.json`，至少包含 `segments`、`candidate_causes`、`counter_evidence`、`next_validation`。

要求：
- 关键主张必须引用 `record_id`，不能编造来源或数字；
- 主动列出反证和未知项，不要把公开讨论当成市场总体；
- 不要声称已经完成真实用户验证；
- 结论要能落到继续、修正或停止。
