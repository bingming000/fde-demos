"""
清洗历史数据 + 建库 — 按 validation-rules.md 第 6 节
原则（很重要，别搞混）：
- 历史数据：缺失不能编造。去重、纠正金额、打旗标，缺的进“未知”桶，保留在 clean 里。
- 只有两类行进隔离区：① 整行重复的订单 ② 数量 <= 0 的订单。
  前者是导入错误，后者数量本身无效，无法算出可信金额。
- 以后新数据：走 validate.py 严格拦截，缺客户/缺日期/缺付款直接不入库。
  所以 SQLite 里历史行的 customer_id / order_date / payment_method 允许 NULL，
  但新插入必须先过 validate_order()，那里面是 NOT NULL。
运行：python3 build_clean_data.py
产出：data_clean/orders_clean.csv（111 行）
      data_clean/orders_quarantine.csv（5 行）
      data_clean/customers_clean.csv（30 行）
      demo1.db
"""
import csv
import sqlite3
from collections import Counter
from pathlib import Path

from validate import clean_customer_name

BASE = Path(__file__).parent
RAW_ORDERS = BASE / "data" / "orders.csv"
RAW_CUSTOMERS = BASE / "data" / "customers.csv"
OUT_DIR = BASE / "data_clean"
DB_PATH = BASE / "demo1.db"

ORDER_FIELDS = ["order_id", "customer_id", "order_date", "product", "quantity",
                "unit_price", "total_amount", "status", "payment_method"]
CLEAN_ORDER_FIELDS = ORDER_FIELDS + ["total_amount_corrected", "data_quality_flags", "is_valid_order"]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    OUT_DIR.mkdir(exist_ok=True)
    raw_orders = read_csv(RAW_ORDERS)
    raw_customers = read_csv(RAW_CUSTOMERS)

    # ---- 客户：只清名字后缀，缺失打旗标，不删除、不合并重名 ----
    name_counts = Counter(clean_customer_name(c["customer_name"]) for c in raw_customers)
    clean_customers = []
    for c in raw_customers:
        name = clean_customer_name(c["customer_name"])
        flags = []
        if name != c["customer_name"]:
            flags.append(f"name_suffix_cleaned:{c['customer_name']}->{name}")
        if not c["region"].strip():
            flags.append("missing_region")
        if not c["email"].strip():
            flags.append("missing_email")
        if not c["phone"].strip():
            flags.append("missing_phone")
        if not c["email"].strip() and not c["phone"].strip():
            flags.append("unreachable_no_email_no_phone")
        if name_counts[name] > 1:
            flags.append(f"duplicate_name:{name}x{name_counts[name]}")
        clean_customers.append({**c, "customer_name": name,
                                "data_quality_flags": ";".join(flags)})

    # ---- 订单：去重 -> 数量异常进隔离 -> 其余纠正金额、打旗标 ----
    seen_ids = set()
    clean_orders, quarantine = [], []
    for o in raw_orders:
        oid = o["order_id"]
        if oid in seen_ids:
            quarantine.append({**o, "quarantine_reason": "duplicate_order_id:整行重复，只留第一次"})
            continue
        seen_ids.add(oid)

        qty = int(o["quantity"])
        if qty <= 0:
            quarantine.append({**o, "quarantine_reason": f"quantity={qty}，必须>0；退货请走状态变更，不要用负数"})
            continue

        flags = []
        if not o["customer_id"].strip():
            flags.append("missing_customer")
        if not o["order_date"].strip():
            flags.append("missing_date")
        if not o["payment_method"].strip():
            flags.append("missing_payment")
        correct_total = qty * int(o["unit_price"])
        if correct_total != int(o["total_amount"]):
            flags.append(f"amount_corrected:{o['total_amount']}->{correct_total}")

        clean_orders.append({
            **o,
            "total_amount": str(correct_total),  # 统一用纠正后的金额
            "total_amount_corrected": str(correct_total),
            "data_quality_flags": ";".join(flags),
            # 口径：有效订单 = 已完成（数量已保证 >0）
            "is_valid_order": "1" if o["status"] == "已完成" else "0",
        })

    # ---- 写 CSV ----
    with open(OUT_DIR / "orders_clean.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CLEAN_ORDER_FIELDS)
        w.writeheader()
        for o in clean_orders:
            w.writerow({k: o[k] for k in CLEAN_ORDER_FIELDS})
    with open(OUT_DIR / "orders_quarantine.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ORDER_FIELDS + ["quarantine_reason"])
        w.writeheader()
        for o in quarantine:
            w.writerow({k: o.get(k, "") for k in ORDER_FIELDS + ["quarantine_reason"]})
    with open(OUT_DIR / "customers_clean.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["customer_id", "customer_name", "region",
                                          "signup_date", "email", "phone", "data_quality_flags"])
        w.writeheader()
        w.writerows(clean_customers)

    # ---- 建 SQLite：约束能拦的用数据库拦，历史缺失用旗标保留 ----
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript("""
    CREATE TABLE customers (
      customer_id TEXT PRIMARY KEY,
      customer_name TEXT NOT NULL,
      region TEXT,
      signup_date TEXT,
      email TEXT,
      phone TEXT,
      data_quality_flags TEXT
    );
    CREATE TABLE orders (
      order_id TEXT PRIMARY KEY,  -- DB-01：主键唯一，拦重复
      customer_id TEXT REFERENCES customers(customer_id),  -- 历史缺失允许 NULL，新单由 validate.py 强制非空
      order_date TEXT,  -- 历史缺失允许 NULL，新单由 validate.py 自动填今天
      product TEXT CHECK (product IN ('空调','冰箱','洗衣机','电视','热水器','风扇')),
      quantity INTEGER CHECK (quantity > 0),  -- DB-04
      unit_price INTEGER CHECK (unit_price > 0),  -- DB-05
      total_amount INTEGER GENERATED ALWAYS AS (quantity * unit_price) STORED,  -- DB-06：不许手填
      status TEXT CHECK (status IN ('已完成','已退货','已取消','待发货')),
      payment_method TEXT,  -- 历史缺失允许 NULL，新单由 validate.py 强制必填
      data_quality_flags TEXT,
      is_valid_order INTEGER
    );
    CREATE VIEW v_valid_orders AS
      SELECT * FROM orders WHERE is_valid_order = 1;
    """)
    for c in clean_customers:
        con.execute(
            "INSERT INTO customers VALUES (?,?,?,?,?,?,?)",
            (c["customer_id"], c["customer_name"], c["region"] or None,
             c["signup_date"], c["email"] or None, c["phone"] or None,
             c["data_quality_flags"] or None))
    for o in clean_orders:
        con.execute(
            "INSERT INTO orders (order_id, customer_id, order_date, product, quantity,"
            " unit_price, status, payment_method, data_quality_flags, is_valid_order)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (o["order_id"], o["customer_id"] or None, o["order_date"] or None,
             o["product"], int(o["quantity"]), int(o["unit_price"]), o["status"],
             o["payment_method"] or None, o["data_quality_flags"] or None,
             int(o["is_valid_order"])))
    con.commit()

    # ---- 核对数：必须和之前手算一致 ----
    valid_count, valid_revenue = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(total_amount),0) FROM v_valid_orders").fetchone()
    total_rows = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    print(f"原始订单: {len(raw_orders)} 行")
    print(f"去重后: {len(seen_ids)} 个唯一 order_id，重复 {len(raw_orders) - len(seen_ids)} 行进隔离")
    print(f"数量异常进隔离: {len([q for q in quarantine if 'quantity' in q['quarantine_reason']])} 行（O1201、O1202）")
    print(f"clean 订单: {len(clean_orders)} 行，隔离: {len(quarantine)} 行，合计 {len(clean_orders) + len(quarantine)} 行")
    print(f"DB 订单: {total_rows} 行")
    print(f"有效订单（已完成）: {valid_count} 单，收入: {valid_revenue} 元")
    print(f"预期: 57 单，316991 元")
    assert valid_count == 57 and valid_revenue == 316991, "核对数不一致，请检查口径"
    print("核对通过")
    con.close()


if __name__ == "__main__":
    main()
