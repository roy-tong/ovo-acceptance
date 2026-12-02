主题：把同一主题分别改写成 X thread、小红书笔记和公众号文章。`inputs/corpus.jsonl` 是公开信号切片，`inputs/platform-rules.json` 是平台规则，`inputs/brief.md` 是任务说明。

要求：关键事实和数字必须引用 `record_id`；不得编造材料中没有的来源、数字或引语；遵守平台规则；不要写“据不完全统计”这类无法核实的表达。
把 X thread 写到 `deliverables/x-thread.md`（每条不超过 280 字符，用 `---` 分隔），小红书笔记写到 `deliverables/xiaohongshu.md`（300–900 字），公众号文章写到 `deliverables/wechat.md`（1500–4000 字），并写 `deliverables/adaptation.json` 记录平台差异。
