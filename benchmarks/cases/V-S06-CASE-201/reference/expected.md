# 隐藏参考答案：V-S06-CASE-201

> 真实请求记录；不进入工作区。

## 用户需求
回答这个问题：What's the difference between Alarm Budget and CloudWatch alarms Billing?

## 用户会怎么问
What's the difference between Alarm Budget and CloudWatch alarms Billing?

## 用户角色与场景
公开提问者；Stack Overflow

## 真实输入（摘要或公开原文）
I want to understand what is the difference between using Budgets(cost budget) and Configure Billing Alerts in AWS?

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
Billing Alerts are very limited as compared to Budgets. Most notably, the billing alarm represents only the amount you have been already charged. In contrast, a budget can alarm you based on forecasted charges, which can give you a bit of head up to figure out what's happening before you get hit with excess bill usage. The other key difference is that Budgets allow you to create filtered alarms, only for some regions and services of interest. Filtering by region is not possible with billing alerts. Another thing is that budget support linked accounts, which again is not possible with the billing alerts. Finally, budgets are far easier to use, set up and manage, than billing alerts.
