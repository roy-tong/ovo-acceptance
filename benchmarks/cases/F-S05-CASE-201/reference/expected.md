# 隐藏参考答案：F-S05-CASE-201

> 真实请求记录；不进入工作区。

## 用户需求
回答这个问题：How to set TextView textStyle such as bold, italic

## 用户会怎么问
How to set TextView textStyle such as bold, italic

## 用户角色与场景
公开提问者；Stack Overflow

## 真实输入（摘要或公开原文）
How to set `TextView` style (bold or italic) within Java and without using the XML layout? In other words, I need to write `android:textStyle` with Java.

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
``` textView.setTypeface(null, Typeface.BOLD_ITALIC); textView.setTypeface(null, Typeface.BOLD); textView.setTypeface(null, Typeface.ITALIC); textView.setTypeface(null, Typeface.NORMAL); ``` To keep the previous typeface ``` textView.setTypeface(textView.getTypeface(), Typeface.BOLD_ITALIC) ```
