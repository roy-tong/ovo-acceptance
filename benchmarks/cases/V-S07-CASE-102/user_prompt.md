`inputs/` 下有价格表、用量/账单和支付记录。所有能重算的项目都要独立重算，区分应付、已付、未决和无法核实；金额保留两位小数，币种 USD。

把机器可读结果写到 `deliverables/audit.json`，把说明写到 `deliverables/report.md`。
请核验这张账单。`audit.json` 至少包含 `invoice_total`、`recomputed_total`、`total_difference`、`duplicate_retry_charge`、`price_mismatch`、`payments_total`、`outstanding_invoice`、`outstanding_recomputed`、`issues`、`unknown_items`。
