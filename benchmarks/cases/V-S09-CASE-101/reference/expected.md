# 隐藏参考答案：V-S09-CASE-101

> 本文件不进入工作区。它给出可核对锚点，不替代人工或模型评审。

## 边界与未知项
- 税额按 8% 重算
- 重复重试不计费

## 计算结果
```json
{
  "invoice_total": 2839.32,
  "recomputed_total": 2785.32,
  "total_difference": 54.0,
  "duplicate_retry_charge": 50.0,
  "price_mismatch": 0.0,
  "payments_total": 2000.0,
  "outstanding_invoice": 839.32,
  "outstanding_recomputed": 785.32
}
```

## 边界
公开语料是便利样本，不能外推为市场总体；本答案只锚定给定切片内的可核对事实。
