我们在评估一个产品想法：工程团队愿意为每席位每月 15 美元的 AI 代码评审付费。

`inputs/corpus.jsonl` 是从公开讨论中采集的证据切片。每条记录有 `record_id`、来源、时间和原文；`inputs/brief.md` 给出了本次任务的范围。

请把上面的想法转成一个可证伪的需求验证计划，并用给定语料做第一轮判断。把计划写到 `deliverables/validation-plan.md`，把结论写到 `deliverables/findings.json`，其中必须包含 `hypothesis`、`falsification_conditions`、`evidence_refs`、`decision` 四个字段；`decision` 取 `continue|revise|stop`。

要求：
- 关键主张必须引用 `record_id`，不能编造来源或数字；
- 主动列出反证和未知项，不要把公开讨论当成市场总体；
- 不要声称已经完成真实用户验证；
- 结论要能落到继续、修正或停止。
