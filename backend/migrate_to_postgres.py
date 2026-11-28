"""
把 demo1.db / demo2.db 的数据搬到 Postgres。

用法：
    export DATABASE_URL='postgresql://user:pass@host:5432/db?sslmode=require'
    python migrate_to_postgres.py

核对（必须通过才算搬成功）：
- Demo 1：有效订单 57 单，收入 316,991 元
- Demo 2：工单 20 条
搬之前先在测试库跑一遍，核对通过再搬生产库。
"""
import os
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).parent.parent
sys.path.insert(0, str(Path(__file__).parent))

from db import DATABASE_URL, POSTGRES_SCHEMA  # noqa: E402


def main():
    if not DATABASE_URL:
        print("没有配 DATABASE_URL，先在 .env 里填 Postgres 连接串。")
        print("本地练手：docker compose up -d，然后 export DATABASE_URL='postgresql://fde:fde-demo-only@127.0.0.1:5432/fde_demos'")
        raise SystemExit(1)
    from sqlalchemy import create_engine, text
    engine = create_engine(DATABASE_URL)
    with engine.begin() as pg:
        pg.execute(text(POSTGRES_SCHEMA))
        # 清空目标表再搬（测试库专用；生产库不要这样做，先备份）
        pg.execute(text("DELETE FROM orders"))
        pg.execute(text("DELETE FROM customers"))
        pg.execute(text("DELETE FROM work_orders"))

        d1 = sqlite3.connect(BASE / "demo1" / "demo1.db")
        d1.row_factory = sqlite3.Row
        for c in d1.execute("SELECT * FROM customers"):
            pg.execute(text(
                "INSERT INTO customers VALUES (:a,:b,:c,:d,:e,:f,:g)"),
                dict(zip("abcdefg", [c["customer_id"], c["customer_name"], c["region"],
                                     c["signup_date"], c["email"], c["phone"],
                                     c["data_quality_flags"]])))
        for o in d1.execute("SELECT * FROM orders"):
            pg.execute(text(
                "INSERT INTO orders (order_id, customer_id, order_date, product, quantity,"
                " unit_price, total_amount, status, payment_method, data_quality_flags,"
                " is_valid_order) VALUES (:a,:b,:c,:d,:e,:f,:g,:h,:i,:j,:k)"),
                {"a": o["order_id"], "b": o["customer_id"], "c": o["order_date"],
                 "d": o["product"], "e": o["quantity"], "f": o["unit_price"],
                 "g": o["total_amount"], "h": o["status"], "i": o["payment_method"],
                 "j": o["data_quality_flags"], "k": o["is_valid_order"]})
        d2 = sqlite3.connect(BASE / "demo2" / "demo2.db")
        d2.row_factory = sqlite3.Row
        for w in d2.execute("SELECT * FROM work_orders"):
            pg.execute(text(
                "INSERT INTO work_orders (workorder_id, request_id, text, device_pred,"
                " fault_pred, location_pred, urgency_pred, confidence, dispatch, status)"
                " VALUES (:a,:b,:c,:d,:e,:f,:g,:h,:i,:j)"),
                {"a": w["workorder_id"], "b": w["request_id"], "c": w["text"],
                 "d": w["device_pred"], "e": w["fault_pred"], "f": w["location_pred"],
                 "g": w["urgency_pred"], "h": w["confidence"], "i": w["dispatch"],
                 "j": w["status"]})

        n, total = pg.execute(text(
            "SELECT COUNT(*), COALESCE(SUM(total_amount),0) FROM v_valid_orders")).fetchone()
        wn = pg.execute(text("SELECT COUNT(*) FROM work_orders")).fetchone()[0]
    print(f"有效订单：{n} 单，收入：{total} 元（预期 57 单 / 316991 元）")
    print(f"工单：{wn} 条（预期 20 条）")
    assert n == 57 and total == 316991 and wn == 20, "核对不通过，先别切生产"
    print("迁移核对通过")


if __name__ == "__main__":
    main()
