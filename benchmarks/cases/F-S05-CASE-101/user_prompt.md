主题：用给定的个人风格写一篇关于 AI 工具选型的短文。`inputs/corpus.jsonl` 是公开信号切片，`inputs/platform-rules.json` 是平台规则，`inputs/brief.md` 是任务说明。

要求：关键事实和数字必须引用 `record_id`；不得编造材料中没有的来源、数字或引语；遵守平台规则；不要写“据不完全统计”这类无法核实的表达。
`inputs/voice-profile.json` 是授权风格。把文章写到 `deliverables/article.md`，把风格检查写到 `deliverables/voice-check.json`，至少包含 `tone`、`forbidden_used`（应为空数组）、`samples`。
