# 真实授权输入

这里是从 `private_case` 升级到 `real_authorized` 的入口。**当前没有已签署授权，`real_authorized` 仍为 0。**

## 升级条件

一条私有用例要成为 `real_authorized`，必须同时具备：

1. 具名用户同意：`authorized_by` 是真实姓名或可核验身份；
2. 授权范围：`scope` 说明可用于评测、是否可公开、是否可再分发；
3. 同意引用：`consent_ref` 指向可回读的同意记录；
4. 具名验收：`accepted_by`、`accepted_at` 和验收结论；
5. 保留期与撤回方式：`retention`、`withdrawal`；
6. 不复制原始私有 prompt、联系人和登录态。

## 候选（尚未授权）

见 `candidates.json`。这些只是候选，不代表已经获得同意。

## 升级

```bash
python3 scripts/promote_real_authorized.py \
  --case A-GOLF-DISCOVERY-01 \
  --consent benchmarks/real-authorization/consent-template.json \
  --apply
```

没有签署的 consent 会被拒绝；脚本只写入 `benchmarks-private/real-authorized/`，不进入公开树。
