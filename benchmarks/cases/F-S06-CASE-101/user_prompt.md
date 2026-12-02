主题：在不改变事实和作者立场的前提下编辑给定原稿。`inputs/corpus.jsonl` 是公开信号切片，`inputs/platform-rules.json` 是平台规则，`inputs/brief.md` 是任务说明。

要求：关键事实和数字必须引用 `record_id`；不得编造材料中没有的来源、数字或引语；遵守平台规则；不要写“据不完全统计”这类无法核实的表达。
`inputs/draft.md` 是原稿。把编辑稿写到 `deliverables/edited.md`，把修改记录写到 `deliverables/edit-log.json`，至少包含 `changes`（不少于 5 条）、`facts_preserved`（必须为 true）。不得新增原稿没有的事实。
