"""
解析微信群里的下单消息，校验后入库（Demo 1 实时同步的“进来”那一步）。

约定格式（见 backend/README.md）：
    下单：罗丹 电视 2台 4299 微信 已完成
    下单：吴敏 空调 1台 4199 支付宝 待发货
字段顺序：客户名 产品 数量 单价 付款方式 状态
- 客户名：写客户表里的名字，或客户号 C005；重名 / 查无此人 → 进复核，不自动入库。
- 状态没写默认“待发货”；付款方式没写 → 拦截，让他补。
- 金额永远重算：数量 × 单价。群里写的金额（如果写了）只用来比对，不采信。
- order_id：群消息没有 order_id，系统自动生成 W + 日期 + 序号，
  如 W20261128-001。重复导入靠“客户+产品+数量+单价+日期”去重提示，
  不是靠 order_id（群里本来就没有 order_id）。

用法：
    from ingest_wechat import parse_order_text, ingest_order_text
    parsed, err = parse_order_text("下单：罗丹 电视 2台 4299 微信 已完成")
    result = ingest_order_text(text, sender="销售小王")
    # result = {"ok": True, "order_id": ..., "total_amount": 8598}
    # 或 {"ok": False, "errors": [...], "quarantine_reason": ...}
"""
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

# 让 ingest 能 import demo1/validate.py 和 backend/db.py
BASE = Path(__file__).parent.parent
sys.path.insert(0, str(BASE / "demo1"))
sys.path.insert(0, str(Path(__file__).parent))

from validate import validate_order  # noqa: E402
from db import (DATABASE_URL, DEMO1_SQLITE, find_customer_pg, insert_order,  # noqa: E402
                pg_all_order_ids, pg_order_ids_like)

PRODUCTS = {"空调", "冰箱", "洗衣机", "电视", "热水器", "风扇"}
PAYMENTS = {"微信", "支付宝", "银行卡", "现金", "赊账", "月结"}
STATUSES = {"已完成", "已退货", "已取消", "待发货"}

# 下单：罗丹 电视 2台 4299 微信 已完成
# 数量后面的“台/个/件”可有可无；付款、状态可省（省了按默认值/拦截处理）
ORDER_RE = re.compile(
    r"下单[：:]\s*(?P<customer>\S+)\s+"
    r"(?P<product>空调|冰箱|洗衣机|电视|热水器|风扇)\s+"
    r"(?P<quantity>\d+)\s*[台个件]?\s+"
    r"(?P<unit_price>\d+)"
    r"(?:\s+(?P<payment>微信|支付宝|银行卡|现金|赊账|月结))?"
    r"(?:\s+(?P<status>已完成|已退货|已取消|待发货))?"
    r"\s*$"
)


def _resolve_customer(name_or_id: str) -> tuple[str | None, str | None]:
    """名字/客户号 → customer_id。查不到或重名返回 (None, 原因)。"""
    if DATABASE_URL:
        rows = find_customer_pg(name_or_id)
        if len(rows) == 1:
            return rows[0][0], None
        if len(rows) > 1:
            ids = ", ".join(r[0] for r in rows)
            return None, f"客户名 {name_or_id} 重名（{ids}），请写客户号"
        return None, f"客户名 {name_or_id} 不存在，请先建客户"
    with sqlite3.connect(DEMO1_SQLITE) as con:
        if re.fullmatch(r"C\d{3}", name_or_id):
            row = con.execute(
                "SELECT customer_id FROM customers WHERE customer_id = ?",
                (name_or_id,)).fetchone()
            return (row[0], None) if row else (None, f"客户号 {name_or_id} 不存在")
        # 按名字查：先去掉 _7 这类后缀再查
        clean = re.sub(r"_\d+$", "", name_or_id.strip())
        rows = con.execute(
            "SELECT customer_id, customer_name FROM customers WHERE customer_name = ?",
            (clean,)).fetchall()
        if len(rows) == 1:
            return rows[0][0], None
        if len(rows) > 1:
            ids = ", ".join(r[0] for r in rows)
            return None, f"客户名 {clean} 重名（{ids}），请写客户号"
        return None, f"客户名 {clean} 不存在，请先建客户"


def _next_order_id() -> str:
    today = date.today().strftime("%Y%m%d")
    if DATABASE_URL:
        n = len(pg_order_ids_like(f"W{today}-"))
        return f"W{today}-{n + 1:03d}"
    with sqlite3.connect(DEMO1_SQLITE) as con:
        n = con.execute(
            "SELECT COUNT(*) FROM orders WHERE order_id LIKE ?", (f"W{today}-%",)).fetchone()[0]
    return f"W{today}-{n + 1:03d}"


def parse_order_text(text: str) -> tuple[dict | None, str | None]:
    """只解析，不校验、不入库。失败返回 (None, 原因)。"""
    m = ORDER_RE.match((text or "").strip())
    if not m:
        return None, ("格式不对，请按这个发：下单：罗丹 电视 2台 4299 微信 已完成\n"
                      "顺序是：客户名 产品 数量 单价 付款方式 状态")
    d = m.groupdict()
    customer_id, err = _resolve_customer(d["customer"])
    if err:
        return None, err
    return {
        "customer_id": customer_id,
        "product": d["product"],
        "quantity": int(d["quantity"]),
        "unit_price": int(d["unit_price"]),
        "payment_method": d.get("payment") or "",
        "status": d.get("status") or "待发货",
        "order_date": date.today().isoformat(),
    }, None


def ingest_order_text(text: str, sender: str = "") -> dict:
    """解析 → 校验（validate.py）→ 去重 → 入库。返回 ok / errors。"""
    parsed, err = parse_order_text(text)
    if err:
        return {"ok": False, "errors": [err], "quarantine_reason": err}
    if DATABASE_URL:
        existing = pg_all_order_ids()
    else:
        with sqlite3.connect(DEMO1_SQLITE) as con:
            existing = {r[0] for r in con.execute("SELECT order_id FROM orders")}
    # 先给一个临时 order_id 做校验（校验要查重复）
    parsed["order_id"] = _next_order_id()
    cleaned, errors = validate_order(parsed, existing_ids=existing)
    if errors:
        return {"ok": False, "errors": errors, "quarantine_reason": "; ".join(errors)}
    # 校验通过才真正入库；total_amount 已由 validate_order 重算好
    order = {
        "order_id": cleaned["order_id"],
        "customer_id": cleaned["customer_id"],
        "order_date": cleaned["order_date"],
        "product": cleaned["product"],
        "quantity": int(cleaned["quantity"]),
        "unit_price": int(cleaned["unit_price"]),
        "status": cleaned["status"],
        "payment_method": cleaned.get("payment_method"),
        "data_quality_flags": f"source:wechat-group;sender:{sender}" if sender else "source:wechat-group",
    }
    try:
        insert_order(order)
    except Exception as e:
        return {"ok": False, "errors": [f"入库失败（疑似重复）：{e}"], "quarantine_reason": str(e)}
    return {"ok": True, "order_id": order["order_id"],
            "total_amount": order["quantity"] * order["unit_price"],
            "customer_id": order["customer_id"], "status": order["status"]}
