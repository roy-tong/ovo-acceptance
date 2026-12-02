`inputs/` 下有价格表、用量/账单和支付记录。所有能重算的项目都要独立重算，区分应付、已付、未决和无法核实；金额保留两位小数，币种 USD。

把机器可读结果写到 `deliverables/audit.json`，把说明写到 `deliverables/report.md`。
请判断采用新工具前后的成本变化是否带来业务结果变化。`audit.json` 至少包含 `before_cost_per_task`、`after_cost_per_task`、`cost_delta_pct`、`outcome_delta_pct`、`causal_claim`。`causal_claim` 必须是 `false`，除非有随机分组证据。
