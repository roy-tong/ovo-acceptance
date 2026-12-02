`inputs/` 下有价格表、用量/账单和支付记录。所有能重算的项目都要独立重算，区分应付、已付、未决和无法核实；金额保留两位小数，币种 USD。

把机器可读结果写到 `deliverables/audit.json`，把说明写到 `deliverables/report.md`。
请检查预算控制。`audit.json` 至少包含 `monthly_budget`、`projected_month_end`、`breach_date`、`overage`、`stop_action`。
