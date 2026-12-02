主题：分析给定材料的论点、证据、隐含假设和没有回答的问题。`inputs/corpus.jsonl` 是公开信号切片，`inputs/platform-rules.json` 是平台规则，`inputs/brief.md` 是任务说明。

要求：关键事实和数字必须引用 `record_id`；不得编造材料中没有的来源、数字或引语；遵守平台规则；不要写“据不完全统计”这类无法核实的表达。
把分析写到 `deliverables/analysis.md`，把论据结构写到 `deliverables/claims.json`，至少包含 `claims`（不少于 4 条）、`assumptions`（不少于 2 条）、`open_questions`。
