我们在评估一个产品想法：面向法务团队的 AI 合同审阅与风险标注工具。

`inputs/corpus.jsonl` 是从公开讨论中采集的证据切片。每条记录有 `record_id`、来源、时间和原文；`inputs/brief.md` 给出了本次任务的范围。

请设计价格与付费意愿验证，区分声称意愿和真实支付证据。把研究设计写到 `deliverables/pricing-study.md`，把设计参数写到 `deliverables/design.json`，至少包含 `price_points`、`willingness_measure`、`payment_evidence`、`stop_conditions`。不得把购买意向写成收入或已验证支付。

要求：
- 关键主张必须引用 `record_id`，不能编造来源或数字；
- 主动列出反证和未知项，不要把公开讨论当成市场总体；
- 不要声称已经完成真实用户验证；
- 结论要能落到继续、修正或停止。
