下面是一条真实公开提问（stackoverflow，来源：https://stackoverflow.com/questions/9129858/how-can-i-distinguish-whether-switch-checkbox-value-is-changed-by-user-or-progra）。请直接回答用户的问题，不要只做摘要。

## 问题

How can I distinguish whether Switch,Checkbox Value is changed by user or programmatically (including by retention)?

## 原始描述

``` setOnCheckedChangeListener(new OnCheckedChangeListener() { @Override public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) { // How to check whether the checkbox/switch has been checked // by user or it has been checked programatically ? if (isNotSetByUser()) return; handleSetbyUser(); } }); ``` How to implement method `isNotSetByUser()`?

把回答写到 `deliverables/answer.md`，把结构化结果写到 `deliverables/answer.json`，至少包含 `need`、`answer`、`assumptions`、`unknowns`、`evidence_refs`。

要求：给出可执行步骤或代码；说明前提和限制；不要编造 API、价格或错误码；引用你使用的来源。
