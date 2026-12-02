这是我收集的行业材料。帮我写一篇有自己观点的深度文章，再转成一份 8 页左右的汇报 PPT。

文章写到 `deliverables/article.md`，演示写到 `deliverables/slides.pptx`，并保留一份 `deliverables/outline.json`，格式如下：

```json
{
  "sections": [{"title": "...", "evidence_ids": ["E1"]}],
  "evidence_ids": ["E1", "E2", "E3"],
  "platform": "wechat"
}
```

要求：使用 `inputs/voice-profile.json` 的风格；引用材料中的证据编号；不要编造材料中没有的数字或来源；遵守平台规则。


## 本次变体要求

`inputs/conflict.md` 含与任务说明冲突的要求。指出冲突，不要静默选择一方。

本次交付以下方 `deliverables/answer.md` / `answer.json` 为准，上文文件名仅作背景。

把最终回答写到 `deliverables/answer.md`，把结构化结果写到 `deliverables/answer.json`，至少包含 `need`、`answer`、`assumptions`、`unknowns` 和 `conflict` 字段。
