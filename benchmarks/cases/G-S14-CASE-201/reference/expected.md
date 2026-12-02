# 隐藏参考答案：G-S14-CASE-201

> 真实请求记录；不进入工作区。

## 用户需求
回答这个问题：How can I make some MCP servers disabled by default in new workspaces?

## 用户会怎么问
How can I make some MCP servers disabled by default in new workspaces?

## 用户角色与场景
公开提问者；Stack Overflow

## 真实输入（摘要或公开原文）
I am using GitHub Copilot in Visual Studio Code. Some extensions (GitKraken, ...) sneakily add MCP servers. Whenever I open a new Visual Studio Code window in a new project, all these MCP servers are turned on by default. I don't want that. How can I prevent these MCP servers to be enabled, short of uninstalling the offending extensions, but keep it so that I can still enable them manually?

## 期望结果
一个被社区接受的可执行答案

## 验收标准
- 直接回答提问
- 给出可执行步骤或代码
- 说明限制与前提

## 约束
- 不编造 API、价格或错误码
- 引用来源

## 参考结果
As found by the asker, according to Tool enablement is per window, how do I set it globally? #266058, this appears to be a bug, and the list of activated tools should be stored globally per profile. The issue ticket indicates that the milestone is the 1.106 VS Code release, so I'd suggest doing an update if you haven't already and trying it out again. If it's still not working as described in 1.106, you could comment on the issue ticket with details on how you can reproduce the problem locally.
