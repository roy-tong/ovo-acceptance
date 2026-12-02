下面是一条真实公开提问（ask_hn），请直接回答用户的问题，不要只做摘要。

## 问题

Ask HN: What portion of your cloud budget is spent on VMs?

## 原始描述

I've come up with a way of dynamically bidding on spot instances across multiple clouds that results in VM compute (bare metal or containers) that's a fraction of the normal cost (think 80%+ cheaper than reserved, 50%+ cheaper than standard spot).But, to be worth the effort to turn this into a proper framework that you could use to run a container via Terraform, I'm trying to quantify what portion of the 'average' cloud spend is VMs, as opposed to managed SaaS products (message queues, serverless databases, S3, etc). I don't want to spend the time solving a problem if nobody has the problem anymore.If you're reading this and work in cloud, could you kindly comment a rough % of what you've seen being spent on raw VMs as opposed to SaaS services, now and historically?Thanks!

把回答写到 `deliverables/answer.md`，把结构化结果写到 `deliverables/answer.json`，至少包含 `need`、`answer`、`assumptions`、`unknowns`、`evidence_refs`。

要求：给出可执行步骤或代码；说明前提和限制；不要编造 API、价格或错误码；引用你使用的来源。
