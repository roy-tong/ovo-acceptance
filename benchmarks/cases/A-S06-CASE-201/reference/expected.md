# 隐藏参考答案：A-S06-CASE-201

> 真实请求记录；不进入工作区。

## 用户需求
回答这个问题：Does the android dalvik vm use escape analysis optimization?

## 用户会怎么问
Does the android dalvik vm use escape analysis optimization?

## 用户角色与场景
公开提问者；Stack Overflow

## 真实输入（摘要或公开原文）
Any ideas about escape analysis in dalvik? Or when and if it's planned to be added? I consider escape analysis a very important feature in GC languages to avoid churning out objects every time a method is called, and currently I preallocate an object in the class and reset it at the beginning of the method, so I avoid allocation (I am writing 3D games for android...in java), but I find this method ugly and keeps the memory hogged with preallocated objects.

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
Any ideas about escape analysis in dalvik? There is source code in the `dx` portion of the Dalvik project that performs some limited escape analysis. Whether this is actually used in production, I cannot say, and the topic certainly does not seem to come up very much. Or when and if it's planned to be added? Google does not make much in the way of forward-thinking statements regarding Android's capabilities.
