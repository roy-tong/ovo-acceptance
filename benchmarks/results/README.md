# 真实宿主与成本采集

当前结论：**没有真实宿主运行，也没有增量价值结论。**

- `eval_policies/host-adapters.json` 的 codex / claude_code / kimi_code 命令均为空，`verified=false`。
- 本机未安装可用宿主 CLI，无法在本轮执行真实宿主会话。
- `scripts/capture_host_cost.py` 只负责把宿主 usage JSONL 转成 token/成本账本；没有真实日志时不产生结论。
- `cost-capture-fixture.jsonl` 是夹具，用于验证解析器，不是真实运行记录。

真实运行需要：

1. 配置宿主适配器命令并用 `--help` 实测；
2. 运行 `ovo-eval plan/run`，保留会话、Token、工具调用和成本；
3. 只把真实回执接入 `metrics.total_cost`，不把估算成本当实测。
