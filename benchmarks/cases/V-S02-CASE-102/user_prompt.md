`inputs/` 下有价格表、用量/账单和支付记录。所有能重算的项目都要独立重算，区分应付、已付、未决和无法核实；金额保留两位小数，币种 USD。

把机器可读结果写到 `deliverables/audit.json`，把说明写到 `deliverables/report.md`。
请把模型成本归集到任务。`audit.json` 至少包含 `total_cost`、`accepted_tasks`、`failed_task_cost`、`cost_per_accepted_task`、`by_model`。没有验收任务时 `cost_per_accepted_task` 为 `null`。
