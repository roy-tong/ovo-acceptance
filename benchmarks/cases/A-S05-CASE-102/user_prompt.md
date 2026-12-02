我们在评估一个产品想法：面向中小施工队的工地安全检查、整改闭环与合规留档工具。

`inputs/corpus.jsonl` 是从公开讨论中采集的证据切片。每条记录有 `record_id`、来源、时间和原文；`inputs/brief.md` 给出了本次任务的范围。

请识别直接方案和替代方案，比较能力与定位，指出尚未验证的差异化机会。把分析写到 `deliverables/competitive-landscape.md`，把比较矩阵写到 `deliverables/matrix.json`，至少包含 `alternatives`（不少于 3 个）、`dimensions`、`unverified_gaps` 三个字段。

要求：
- 关键主张必须引用 `record_id`，不能编造来源或数字；
- 主动列出反证和未知项，不要把公开讨论当成市场总体；
- 不要声称已经完成真实用户验证；
- 结论要能落到继续、修正或停止。
