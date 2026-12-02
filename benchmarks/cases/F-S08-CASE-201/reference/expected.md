# 隐藏参考答案：F-S08-CASE-201

> 真实请求记录；不进入工作区。

## 用户需求
回答这个问题：What Does HN Recommend for Presentation Slide Creation

## 用户会怎么问
What Does HN Recommend for Presentation Slide Creation

## 用户角色与场景
公开提问者；Hacker News Ask HN

## 真实输入（摘要或公开原文）
I'm going to be making a presentation at the next LA HN meetup, and I just realized that I haven't had to make slides in ages. What software do my fellow coders recommend? I run Ubuntu, but would prefer something web based if at all possible.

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
I usually use LaTeX with one of the presentation packages, but if you don't already use/like LaTeX or have significant math, it might not be worth the effort.Prezi has lately been getting a lot of use at various conferences. Initially Prezi presentations got a lot of positive reception just for the novelty, but I think it's used enough these days that that part might be diminishing. http://prezi.com/OO Impress and Google Docs presentations are fine for relatively simple things. OO Impress can probably do more complex things too, but I find it sort of clunky to use.I actually did one presentation in just some hand-coded HTML with prev/next buttons. One advantage to that approach is that you can fairly easily include editable, executable .js code examples. I have had good luck with 280Slides: http://www.280slides.com/But, don't expect the site to be completely without quirks. Leave yourself plenty of time to put the slides together, and export a file before your presentation just in case. I did have a little trouble getting their software to work occasionally. I recommend slidedown - http://github.com/nakajima/slidedown. It processes markdown into great looking HTML slides that have code highlighting via pygments. I used it recently for a JavaScript presentation - http://jpignata.github.com/jasmine-bkjs
