# 隐藏参考答案：F-S06-CASE-201

> 真实请求记录；不进入工作区。

## 用户需求
回答这个问题：Ask HN: Why is programming editing text?

## 用户会怎么问
Ask HN: Why is programming editing text?

## 用户角色与场景
创业者/开发者；Stack Exchange: news.ycombinator.com

## 真实输入（摘要或公开原文）
What you care about as a programmer is what your code does, right? Basically whatever the compiler has after lexical analysis (except for comments maybe).So why do we bother with all that coding style stuff if we could make an IDE that edits the program itself instead of text? (I get that text is a universal format, but that doesn't mean we have to edit it directly.)Instead of editing text you could choose to "declare a function", "rename this identifier" or "call function x with y and z arguments" and then save it with some coding style.Is there such an IDE? I know what I'm describing is pretty much visual programming, but I mean for "text" languages.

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
Because smarter people than I have answered this question:> Programs must be written for people to read, and only incidentally for machines to execute. - AbelsonAs to why that might be the case: when the bugs you wrote are found; the edge-cases you missed are discovered; or the vulnerabilities you didn’t know about it are unearthed, another person, sometimes future you, will have to read your intentions; try to interpret them; and address the above. When you code, you are telling a story and are in control of the narrative. When you paint a picture (I.e. graphical) you have less control over the narrative and interpretation.Or at least that’s my hot-take. Previous related discussions that may contain insights:https://news.ycombinator.com/item?id=6964369https://news.ycombinator.com/item?id=9495836https://news.ycombinator.com/item?id=10099611https://news.ycombinator.com/item?id=13578256https://news.ycombinator.com/item?id=13773813https://news.ycombinator.com/item?id=14278605https://news.ycombinator.com/item?id=14609215https://news.ycombinator.com/item?id=15160030 "we" tried that 15-20 years ago, and while there was a lot of hype around the so called 4th gen languages (https://en.wikipedia.org/wiki/Fourth-generation_programming_...).It turned out, at least with that iteration of tools, that smaller programs were somewhat easier to write, but larger ones took about the same time, and (at least where i worked) people agreed that it was very hard to understand the flow of the program for new people, or even if you had to maintain something after an extended period of time.Another problem is that you're somewhat limited to what the language designer envisioned, and if the IDE doesn't have a "building block" for what you're trying to do, you will spend a lot of time working around it.We had maybe a couple hundred large "point and click programmed" programs, and they've all been replaced by something written in a traditional programming language. Maybe it's because it has already been "prototyped", but rewriting it in the traditional programming language has actually been faster than writing the original program Some of these programs have been untouched for 15 years, so i doubt anyone remembers much about how it was implemented to begin with. Great area to think about. Now is probably the best time ever to try something in this space.Rationale: The modern Apple-using programmer wants something to do with their touch bar, there are more meta keys than they can use, they are running a machine with huge graphics capabilities that are underutilized.Some ideas: Full screen, keyboard-driven navigation (meta-arrow = codeblock, meta-arrow = window/file), meta keys for compile/test/git commit/diff. Combine tmux, vi/emacs, Visual Studio, FileMerge.Try it and see. Don't listen to others. Sometimes rethinking things for the ground up is for the best. Worst case you learn. Supportive wisdom:To be original you don't have to be first - you just have to be different and better. - Adam GrantExperience doesn't matter. The rate of learning matters. First principles thinking matters. - Vinod KhoslaLight speed analysis: What is the best theoretical performance I could achieve with this design? What is the real information content being transferred and at what rate of change? What is the underlying latency and bandwidth between components? Could the approach ever achieve the performance goals or does it need a rethink? Understand the true performance characteristics of your building blocks rather than focusing on functional characteristics. - Terry Crowley
