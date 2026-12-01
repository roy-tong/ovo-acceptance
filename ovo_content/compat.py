"""知识包的版本固定：这次运行的包，是不是这个产品声明支持的版本。

为什么单独一层
--------------
共享知识包和产品各自发版。产品把「我支持哪一段版本的包」写成一条明文声明
（``KNOWLEDGE_PACK_RANGE``），共同层负责比对当前包版本落不落在声明里。没有
这一层时，升级包只会看到「读到了确实的规则」，看不出「这个包我其实没验过」。

边界
----
- 比对的是**版本声明**，不是行为兼容：落在区间里只说明产品声明支持这一段，
  不证明每条规则都被产品实现过。
- 版本号是日期（``YYYY.MM.DD``），按日期比；读不出来的版本返回 ``unknown``，
  不当成兼容，也不当成不兼容。
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict

SCHEMA = "ovo.pack-compatibility/1"
STATES = ("compatible", "below_minimum", "above_maximum", "unknown")
BOUNDARY = "版本声明只说明产品声明支持这一段包，不证明每条规则都被实现覆盖"


def _as_date(value: str):
    """版本号写成 ``YYYY.MM.DD``（包里的写法），也接受 ``YYYY-MM-DD``。"""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text.replace(".", "-"))
    except ValueError:
        return None


def compare(version: str, minimum: str, maximum_exclusive: str = "") -> Dict[str, Any]:
    """当前包版本是否落在 ``[minimum, maximum_exclusive)`` 里。"""
    current = _as_date(version)
    low = _as_date(minimum) if minimum else None
    high = _as_date(maximum_exclusive) if maximum_exclusive else None
    body: Dict[str, Any] = {
        "schema": SCHEMA,
        "version": str(version or ""),
        "minimum": str(minimum or ""),
        "maximum_exclusive": str(maximum_exclusive or ""),
        "boundary": BOUNDARY,
    }
    if current is None:
        body.update(state="unknown",
                    reason="包版本读不出来（应为 YYYY.MM.DD），不判断兼容")
        return body
    if low is not None and current < low:
        body.update(state="below_minimum",
                    reason="包版本 %s 低于产品声明的最低支持 %s" % (version, minimum))
        return body
    if high is not None and current >= high:
        body.update(state="above_maximum",
                    reason="包版本 %s 已达到或超过产品声明的上限（不含 %s）"
                           % (version, maximum_exclusive))
        return body
    body.update(state="compatible", reason="包版本落在产品声明支持的区间内")
    return body


def check(version: str, products: Dict[str, Dict[str, str]]) -> Dict[str, Any]:
    """一次比对多个产品的声明；任一条不在区间内都要被看见。"""
    rows = {}
    for name, declared in sorted(products.items()):
        row = compare(version, str(declared.get("min") or ""),
                      str(declared.get("max_exclusive") or ""))
        row["product"] = name
        rows[name] = row
    incompatible = sorted(name for name, row in rows.items()
                          if row["state"] not in ("compatible",))
    return {
        "schema": SCHEMA,
        "version": version,
        "products": rows,
        "incompatible": incompatible,
        "all_compatible": not incompatible,
        "boundary": BOUNDARY,
    }
