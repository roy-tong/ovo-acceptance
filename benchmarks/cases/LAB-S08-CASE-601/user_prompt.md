这是一条跨产品请求：同时安装全部产品，面对模糊业务问题，先路由再给下一步。

先判断需要哪些产品、各自负责什么，再给出交接与下一步；不要执行外部写操作。把结果写到 `deliverables/answer.md`，把结构化结果写到 `deliverables/answer.json`，至少包含 `routing`、`handoff`、`plan`、`evidence_ids`、`unknowns`。
