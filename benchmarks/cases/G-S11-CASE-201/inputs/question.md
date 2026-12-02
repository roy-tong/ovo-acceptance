# 原始问题

How can I distinguish whether Switch,Checkbox Value is changed by user or programmatically (including by retention)?

``` setOnCheckedChangeListener(new OnCheckedChangeListener() { @Override public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) { // How to check whether the checkbox/switch has been checked // by user or it has been checked programatically ? if (isNotSetByUser()) return; handleSetbyUser(); } }); ``` How to implement method `isNotSetByUser()`?
