# 隐藏参考答案：G-S11-CASE-201

> 真实请求记录；不进入工作区。

## 用户需求
回答这个问题：How can I distinguish whether Switch,Checkbox Value is changed by user or programmatically (including by retention)?

## 用户会怎么问
How can I distinguish whether Switch,Checkbox Value is changed by user or programmatically (including by retention)?

## 用户角色与场景
公开提问者；Stack Overflow

## 真实输入（摘要或公开原文）
``` setOnCheckedChangeListener(new OnCheckedChangeListener() { @Override public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) { // How to check whether the checkbox/switch has been checked // by user or it has been checked programatically ? if (isNotSetByUser()) return; handleSetbyUser(); } }); ``` How to implement method `isNotSetByUser()`?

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
Answer 2: A very simple answer: Use on OnClickListener instead of OnCheckedChangeListener ``` someCheckBox.setOnClickListener(new OnClickListener(){ @Override public void onClick(View v) { // you might keep a reference to the CheckBox to avoid this class cast boolean checked = ((CheckBox)v).isChecked(); setSomeBoolean(checked); } }); ``` Now you only pick up click events and don't have to worry about programmatic changes. Answer 1: I have created a wrapper class (see Decorator Pattern) which handles this problem in an encapsulated way: ``` public class BetterCheckBox extends CheckBox { private CompoundButton.OnCheckedChangeListener myListener = null; private CheckBox myCheckBox; public BetterCheckBox(Context context) { super(context); } public BetterCheckBox(Context context, CheckBox checkBox) { this(context); this.myCheckBox = checkBox; } // assorted constructors here... @Override public void setOnCheckedChangeListener( CompoundButton.OnCheckedChangeListener listener){ if(listener != null) { this.myListener = listener; } myCheckBox.setOnCheckedChangeListener(listener); } public void silentlySetChecked(boolean checked){ toggleListener(false); myCheckBox.setChecked(checked); toggleListener(true); } private void toggleListener(boolean on){ if(on) { this.setOnCheckedChangeListener(myListener); } else { this.setOnCheckedChangeListener(null); } } } ``` CheckBox can still be declared the same in XML, but use this when initializing your GUI in code: ``` BetterCheckBox myCheckBox; // later... myCheckBox = new BetterCheckBox(context, (CheckBox) view.findViewById(R.id.my_check_box)); ``` If you want to set checked from code without triggering the listener, call `myCheckBox.silentlySetChecked(someBoolean)` instead of `setChecked`.
