# 隐藏参考答案：V-S07-CASE-201

> 真实请求记录；不进入工作区。

## 用户需求
回答这个问题：Exact Online import GLTransactions with automatic reconciliation

## 用户会怎么问
Exact Online import GLTransactions with automatic reconciliation

## 用户角色与场景
公开提问者；Stack Overflow

## 真实输入（摘要或公开原文）
I am using our query tool to generate XML files for the topic `GLTransactions` of the XML API of Exact Online. The input for these files are XML Audit Files coming from Twinfield (XAF 3.1 format). Since Exact Online has a mixed ledger and lots of constraints, it is not possible to directly load the bank entries. Instead, the bank transactions are posted into a separate General Ledger account of Exact Online with a separate journal as a first step when loading the XML Audit Files from Twinfield. In the next step, the contents in Exact Online of the reserved General Ledger account are posted in the banking journal. Exact Online itself generates the other half as associated transaction lines for the banking general ledger. The query used to generate the bank entries is: ``` create or replace table bank@inmemorystorage as select case when substr(tle.description, 1, instr(tle.description, '/') - 1) = 'BNK' then '20' when substr(tle.description, 1, instr(tle.description, '/') - 1) = 'BNK2' then '21' else '??' end txn_journalcode , txn.financialyear txn_financialyear , txn.financialperiod txn_financialperiod , txn.entrynumber txn_entrynumber , txn.date txn_date , tle.date tle_date , tle.linenumber tle_linenumber , substr(tle.description, instr(tle.description, '/') + 1, instr(tle.description, ':') - instr(tle.description, '/') - 1) tle_glaccountcode_target , substr(tle.description, instr(tle.description, ':') + 2) tle_description , trim(tle.accountcode) tle_accountcode , tle.glaccountcode glaccountcode_source , tle.amountdc tle_amountdc , tle.vatcode tle_vatcode , tle.yourref tle_yourref from exactonlinerest..transactionlines tle join exactonlinerest..transactions txn on tle.entryid = txn.entryid where tle.glaccountcode like '290%' and substr(tle.description, instr(tle.description, '/') + 1, instr(tle.description, ':') - instr(tle.description, '/') - 1) not like '11%' /* Not a bank account. */ order by tle.entrynumber , tle.linenumber select 'GLTransactions\99-Interim-empty.xml' filename , stg.fileprefix || chr(13) || '' || xml || chr(13) || '' || stg.filepostfix filecontents from ( select listagg ( chr(13) || '' || chr(13) || '' || chr(13) || '' || substr(xmlencode(txn_date), 1, 10) || '' || chr(13) || xml || chr(13) || '' , '' ) xml from ( select txn_date , txn_journalcode , txn_financialyear , txn_financialperiod , txn_entrynumber , listagg ( chr(13) || '' || chr(13) || '' || substr(xmlencode(tle_date), 1, 10) || '' || chr(13) || '' || chr(13) || '' || chr(13) || '' || case when tle_description is not null then chr(13) || '' || xmlencode(tle_description) || '' end || case when tle_accountcode is not null then chr(13) || '' end || chr(13) || '' || '' || '' || -1 * tle_amountdc || '' || case when tle_glaccountcode_target like '4%' then '' /* GB = No VAT. */ else '' end || '' || chr(13) || '' , '' ) xml from bank@inmemorystorage group by txn_date , txn_journalcode , txn_financialyear , txn_financialperiod , txn_entrynumber ) ) join settings@inmemorystorage stg on 1=1 ``` In the column `tle_yourref` in `bank@inmemorystorage` there is a comma-separated list of associated sales/purchase invoices. When manually entering the General Ledger transaction on the bank journal, the contents of your ref are populated by the reconciliation window. However, when I export the XML file from Exact Online with transactions, the your ref is missing. At this moment I seem uncapable to automatically reconcile through an XML or REST API of Exact Online these transactions in the bank journal. As a workaround you can select each individual account in Reconciliation window (they practically all amount to EUR 0) and then choose Automatic reconciliation. But there are too many accounts to do it with each conversion from Twinfield to Exact Online. Is there an alternative way to associate invoices with the bank transactions through an API (REST or XML) of Exact Online?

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
If there is a 1 on 1 relation between the invoice and the payment (so only 1 invoice and 1 payment) you can use `put invoice entrynumber here` in the bank entry to have it automatically reconciled. Another possibility is to create an XML file with the topic `MatchSets` (see documentation) to have it matched afterwards.
