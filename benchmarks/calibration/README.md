# 专家校准样本

这里是为模型裁判准备的人工校准队列，不是已完成校准。

- 24 个样本，覆盖四个产品各 6 个公开用例。
- `expert_score`、`expert_reviewer`、`expert_notes` 保持空值，等待专家独立评分。
- 只有专家评分完成并记录分歧后，才能用这些样本校准 Rubric 权重或开放模型裁判对专业质量的自动判定。
- 不得把空值当默认分数，也不得用模型自评替代专家评分。

## 字段

| 字段 | 说明 |
| --- | --- |
| `case_id` | 被评分的公开用例 |
| `rubric_ref` | 评分维度与权重 |
| `expert_score` | 0–100；空值表示未评 |
| `expert_reviewer` | 具名专家 |
| `expert_notes` | 理由、分歧与边界 |
| `status` | `pending_expert_review` / `scored` / `disputed` |

## 下一步

1. 用真实宿主运行对应 case，保留输出。
2. 两位专家独立按 Rubric 评分。
3. 记录分歧并计算一致性；分歧样本不能用单一分数掩盖。
