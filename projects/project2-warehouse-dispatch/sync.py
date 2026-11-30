"""Project 2 示例：仓库出入库与配送调度 — 同步逻辑。

前提（示例，不是真实公司）：
公司已经有 WMS + PDA 扫码出入库，也有 ERP 订单和配送系统，
问题是三个系统没接通，调度员每天要在系统之间手动复制粘贴。
这份代码就是中间那层：ERP 来一笔出库单，自动校验、自动生成配送单、按路线自动派司机、记日志。

口径（已定）：
- 出库单唯一键是 order_id，重复的只留 1 笔。
- 缺地址不能派单（司机不知道送去哪），进“待补地址”。
- 要的数量 > 库存不能派单，进“缺货待补”。
- 金额 = 数量 x 单价，重算。
- 手工耗时是示例：派一单 40 分钟 -> 自动 5 分钟；每天手动复制 2 小时 -> 自动同步 0 分钟。
"""
import sqlite3
from datetime import datetime

DB = "project2.db"

# 手工耗时示例（写死在代码里，保证全项目口径一致）
MANUAL_DISPATCH_MINUTES = 40
AUTO_DISPATCH_MINUTES = 5
MANUAL_COPY_HOURS_PER_DAY = 2


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect(db_path=DB):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=DB):
    """建 4 张表。重复跑也没事（IF NOT EXISTS）。"""
    conn = connect(db_path)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS outbound_orders (
        order_id TEXT PRIMARY KEY,
        customer TEXT, product TEXT, category TEXT,
        qty INTEGER, unit_price REAL, total_amount REAL,
        warehouse TEXT, route TEXT, address TEXT,
        stock_available INTEGER, status TEXT, source TEXT, created_at TEXT
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS drivers (
        driver_id TEXT PRIMARY KEY,
        name TEXT, phone TEXT, route TEXT, status TEXT
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS deliveries (
        delivery_id TEXT PRIMARY KEY,
        order_id TEXT, driver_id TEXT, route TEXT,
        status TEXT, created_at TEXT, updated_at TEXT
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS dispatch_log (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id TEXT, action TEXT, detail TEXT, created_at TEXT
    )""")
    conn.commit()
    conn.close()


def log(conn, order_id, action, detail):
    conn.execute(
        "INSERT INTO dispatch_log (order_id, action, detail, created_at) VALUES (?, ?, ?, ?)",
        (order_id, action, detail, now()),
    )


def assign_driver(conn, route):
    """按路线派司机：选这条路线上当前配送单最少的司机，平局选编号小的。"""
    rows = conn.execute(
        "SELECT driver_id FROM drivers WHERE route = ? AND status = '在岗' ORDER BY driver_id",
        (route,),
    ).fetchall()
    if not rows:
        return None
    best, best_count = None, None
    for r in rows:
        n = conn.execute(
            "SELECT COUNT(*) FROM deliveries WHERE driver_id = ? AND status != '已签收'",
            (r["driver_id"],),
        ).fetchone()[0]
        if best_count is None or n < best_count:
            best, best_count = r["driver_id"], n
    return best


def sync_erp_order(db_path, order):
    """ERP 来一笔出库单：校验 -> 生成配送单 -> 派司机 -> 记日志。

    order 是 dict，至少有：order_id, customer, product, category,
    qty, unit_price, route, address, stock_available。
    返回 dict：{"ok": True/False, "reason": "...", "delivery_id": ... 或 None}
    """
    order_id = order.get("order_id", "")
    conn = connect(db_path)
    try:
        # 1. 重复：order_id 已存在，只留 1 笔
        if conn.execute(
            "SELECT 1 FROM outbound_orders WHERE order_id = ?", (order_id,)
        ).fetchone():
            log(conn, order_id, "拒绝-重复", "ERP 重复推送，只保留第一笔")
            conn.commit()
            return {"ok": False, "reason": "重复出库单", "delivery_id": None}

        # 2. 缺地址：不能派单
        if not (order.get("address") or "").strip():
            qty = int(order.get("qty", 0))
            total = qty * float(order.get("unit_price", 0))
            conn.execute(
                """INSERT INTO outbound_orders
                   (order_id, customer, product, category, qty, unit_price, total_amount,
                    warehouse, route, address, stock_available, status, source, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '待补地址', 'ERP', ?)""",
                (order_id, order.get("customer", ""), order.get("product", ""),
                 order.get("category", ""), qty, float(order.get("unit_price", 0)), total,
                 order.get("warehouse", "主仓"), order.get("route", ""),
                 "", int(order.get("stock_available", 0)), now()),
            )
            log(conn, order_id, "拦截-缺地址", "地址为空，不能派单，等补地址")
            conn.commit()
            return {"ok": False, "reason": "缺地址", "delivery_id": None}

        # 3. 缺货：要的数量 > 库存，不能派单
        if int(order.get("qty", 0)) > int(order.get("stock_available", 0)):
            qty = int(order.get("qty", 0))
            total = qty * float(order.get("unit_price", 0))
            conn.execute(
                """INSERT INTO outbound_orders
                   (order_id, customer, product, category, qty, unit_price, total_amount,
                    warehouse, route, address, stock_available, status, source, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '缺货待补', 'ERP', ?)""",
                (order_id, order.get("customer", ""), order.get("product", ""),
                 order.get("category", ""), qty, float(order.get("unit_price", 0)), total,
                 order.get("warehouse", "主仓"), order.get("route", ""),
                 order.get("address", ""), int(order.get("stock_available", 0)), now()),
            )
            log(conn, order_id, "拦截-缺货",
                f"要 {qty} 件，库存只有 {order.get('stock_available')} 件")
            conn.commit()
            return {"ok": False, "reason": "缺货", "delivery_id": None}

        # 4. 正常：入库 + 生成配送单 + 派司机
        qty = int(order.get("qty", 0))
        total = qty * float(order.get("unit_price", 0))
        conn.execute(
            """INSERT INTO outbound_orders
               (order_id, customer, product, category, qty, unit_price, total_amount,
                warehouse, route, address, stock_available, status, source, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '已派单', 'ERP', ?)""",
            (order_id, order.get("customer", ""), order.get("product", ""),
             order.get("category", ""), qty, float(order.get("unit_price", 0)), total,
             order.get("warehouse", "主仓"), order.get("route", ""),
             order.get("address", ""), int(order.get("stock_available", 0)), now()),
        )
        driver_id = assign_driver(conn, order.get("route", ""))
        delivery_id = "D-" + order_id
        conn.execute(
            """INSERT INTO deliveries
               (delivery_id, order_id, driver_id, route, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, '出库', ?, ?)""",
            (delivery_id, order_id, driver_id, order.get("route", ""), now(), now()),
        )
        log(conn, order_id, "自动派单",
            f"生成配送单 {delivery_id}，派给司机 {driver_id}（{order.get('route', '')}）")
        conn.commit()
        return {"ok": True, "reason": "自动派单成功", "delivery_id": delivery_id}
    finally:
        conn.close()


def advance_delivery(db_path, delivery_id=None):
    """推进到下一步：出库 -> 配送中 -> 已签收；已签收就不再动。

    不传 delivery_id 时，推进最早的一笔未签收配送单。
    返回 dict：{"ok": True/False, "delivery_id": ..., "from": ..., "to": ...}
    """
    conn = connect(db_path)
    try:
        if delivery_id is None:
            row = conn.execute(
                """SELECT delivery_id, status FROM deliveries
                   WHERE status != '已签收' ORDER BY delivery_id LIMIT 1"""
            ).fetchone()
            if row is None:
                return {"ok": False, "delivery_id": None, "from": None, "to": None}
            delivery_id = row["delivery_id"]
        row = conn.execute(
            "SELECT status, order_id FROM deliveries WHERE delivery_id = ?",
            (delivery_id,),
        ).fetchone()
        if row is None:
            return {"ok": False, "delivery_id": delivery_id, "from": None, "to": None}
        old = row["status"]
        nxt = {"出库": "配送中", "配送中": "已签收"}.get(old)
        if nxt is None:
            return {"ok": False, "delivery_id": delivery_id, "from": old, "to": old}
        conn.execute(
            "UPDATE deliveries SET status = ?, updated_at = ? WHERE delivery_id = ?",
            (nxt, now(), delivery_id),
        )
        log(conn, row["order_id"], "推进状态", f"{delivery_id}：{old} -> {nxt}")
        conn.commit()
        return {"ok": True, "delivery_id": delivery_id, "from": old, "to": nxt}
    finally:
        conn.close()


def kpi(db_path=DB):
    """看板 KPI：待出库（出库）/ 配送中 / 已签收、自动派单率。"""
    conn = connect(db_path)
    try:
        total_orders = conn.execute("SELECT COUNT(*) FROM outbound_orders").fetchone()[0]
        n_out = conn.execute("SELECT COUNT(*) FROM deliveries WHERE status='出库'").fetchone()[0]
        n_transit = conn.execute("SELECT COUNT(*) FROM deliveries WHERE status='配送中'").fetchone()[0]
        n_signed = conn.execute("SELECT COUNT(*) FROM deliveries WHERE status='已签收'").fetchone()[0]
        n_deliveries = conn.execute("SELECT COUNT(*) FROM deliveries").fetchone()[0]
        rate = round(n_deliveries / total_orders * 100, 1) if total_orders else 0.0
        return {
            "total_orders": total_orders,
            "deliveries": n_deliveries,
            "pending": n_out,
            "in_transit": n_transit,
            "signed": n_signed,
            "auto_rate_pct": rate,
        }
    finally:
        conn.close()
