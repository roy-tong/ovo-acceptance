# knowledge/ — 族级共享数据

这里放的是**数据**，不是运行时。两个产品可以各自安装、各自运行；只有在 `ovo-lab` 存在时，它们才做一致性校验。

| 目录 | owner | 内容 |
| --- | --- | --- |
| `platforms/` | Folovo（Growovo 贡献增长侧来源，家族层校验） | X / 小红书 / 公众号的平台规则、来源与对账报告 |
| `research/` | Askovo（Folovo / Growovo 补充来源） | 研究采集来源、访问方式、条款、偏差与状态 |

规则：

- 每条平台规则必须带 `kind`、`source_refs`、`scope`、`review_after`；没有来源的只能是 `experimental`。
- 平台技术上限与编辑建议分开：`official_limit: true` 才是硬上限；300–700 与 300–900 可以共存，只要 intent 不同。
- `blocked` 来源保持禁用；`limited` 保留限制；不因为某个产品需要就升级为 `supported`。
- 个人画像不进入这里。它们默认在 `~/.ovo/profiles/<id>/`，可导出、可删除，不提交。
- 数据更新由 `scripts/build_platform_pack.py` 与 `scripts/build_research_registry.py` 生成；生成后必须跑 `ovo_content platforms validate` / `research validate` 与 `tests/test_platform_pack.py` / `test_research_registry.py`。
