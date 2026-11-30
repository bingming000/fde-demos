"""Project 2 示例：仓库出入库与配送调度 — 同步逻辑。

前提（示例，不是真实公司）：
公司已经有 WMS + PDA 扫码出入库，也有 ERP 订单和配送系统，
问题是三个系统没接通，调度员每天要在系统之间手动复制粘贴。
这份代码就是中间那层：ERP 来一笔出库单，自动校验、自动生成配送单、按路线自动派司机、记日志。

注意：这里没有真接 ERP / WMS 的接口，订单是示例数据，
同步逻辑用 Python 函数模拟中间层。

库存口径（已定）：
- 库存只有一张 stock 表，按商品去重：initial_stock 是建库时的库存，
  current_stock 是扣掉已出库数量后的当前库存。
- 出库单唯一键是 order_id，重复的只留 1 笔。
- 缺地址不能派单（司机不知道送去哪），进“待补地址”。
- 要的数量 > 当前库存不能派单，进“缺货待补”。
- 出库成功就扣库存：current_stock -= 数量；订单行上的 stock_available 记扣完剩下的数。
- 先校验：数量必须是正数、必须是数字；路线必须在司机表里，否则拒绝，司机不会是空的。
- 金额 = 数量 x 单价，重算。
- 手工耗时是示例：派一单 40 分钟 -> 自动 5 分钟；每天手动复制 2 小时 -> 自动同步 0 分钟。
"""
import os
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR, "project2.db")

# 手工耗时示例（写死在代码里，保证全项目口径一致）
MANUAL_DISPATCH_MINUTES = 40
AUTO_DISPATCH_MINUTES = 5
MANUAL_COPY_HOURS_PER_DAY = 2


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect(db_path=DB):
    conn = sqlite3.connect(db_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=DB):
    """建 5 张表。重复跑也没事（IF NOT EXISTS）。"""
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
    cur.execute("""CREATE TABLE IF NOT EXISTS stock (
        product TEXT PRIMARY KEY,
        category TEXT,
        initial_stock INTEGER,
        current_stock INTEGER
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


def _parse_qty(raw):
    """数量必须是正整数。返回 int；不是数字或不是整数就报 ValueError。"""
    if isinstance(raw, bool):
        raise ValueError("数量不是数字")
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        if raw.is_integer():
            return int(raw)
        raise ValueError("数量不是整数")
    text = str(raw).strip()
    if not text:
        raise ValueError("数量为空")
    return int(text)  # "abc"、"5.5" 会报 ValueError


def _parse_number(raw, name):
    """单价 / 库存：必须是数字，否则报 ValueError。"""
    try:
        return float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{name}不是数字")


def get_stock(conn, product):
    """查 stock 表当前库存；没有这行返回 None。"""
    row = conn.execute(
        "SELECT current_stock FROM stock WHERE product = ?", (product,)
    ).fetchone()
    return None if row is None else row["current_stock"]


def seed_stock(conn, product, category, stock_available):
    """新商品第一次出现：按订单给的库存建一行 stock（初始 = 当前）。"""
    conn.execute(
        "INSERT OR IGNORE INTO stock (product, category, initial_stock, current_stock)"
        " VALUES (?, ?, ?, ?)",
        (product, category, stock_available, stock_available),
    )


def sync_erp_order(db_path, order):
    """ERP 来一笔出库单：校验 -> 生成配送单 -> 派司机 -> 扣库存 -> 记日志。

    order 是 dict，至少有：order_id, customer, product, category,
    qty, unit_price, route, address, stock_available。
    返回 dict：{"ok": True/False, "reason": "...", "delivery_id": ... 或 None}

    校验顺序（先校验，再看重复 / 地址 / 库存）：
    数量不是数字、数量 <= 0、单价不是数字、路线不在司机表里 -> 直接拒绝，
    不写订单、不扣库存、不生成配送单。
    """
    order_id = order.get("order_id", "")
    conn = connect(db_path)
    try:
        # 0. 先校验：数量、单价、路线
        try:
            qty = _parse_qty(order.get("qty", 0))
            unit_price = _parse_number(order.get("unit_price", 0), "单价")
        except ValueError:
            log(conn, order_id, "拒绝-数据异常", "数量或单价不是数字")
            conn.commit()
            return {"ok": False, "reason": "数量或单价不是数字", "delivery_id": None}
        if qty <= 0:
            log(conn, order_id, "拒绝-数量异常", f"数量是 {qty}，必须是正数")
            conn.commit()
            return {"ok": False, "reason": "数量必须是正数", "delivery_id": None}
        route = (order.get("route") or "").strip()
        if not conn.execute(
            "SELECT 1 FROM drivers WHERE route = ?", (route,)
        ).fetchone():
            log(conn, order_id, "拒绝-路线异常", f"路线“{route}”没有司机")
            conn.commit()
            return {"ok": False, "reason": "没有这条路线的司机", "delivery_id": None}

        # 库存以 stock 表为准；新商品先按订单给的库存建一行
        product = order.get("product", "")
        category = order.get("category", "")
        try:
            stock_snapshot = int(_parse_number(order.get("stock_available", 0), "库存"))
        except ValueError:
            stock_snapshot = 0
        current = get_stock(conn, product)
        if current is None:
            seed_stock(conn, product, category, stock_snapshot)
            current = stock_snapshot
        total = qty * unit_price

        # 1. 重复：order_id 已存在，只留 1 笔
        if conn.execute(
            "SELECT 1 FROM outbound_orders WHERE order_id = ?", (order_id,)
        ).fetchone():
            log(conn, order_id, "拒绝-重复", "ERP 重复推送，只保留第一笔")
            conn.commit()
            return {"ok": False, "reason": "重复出库单", "delivery_id": None}

        # 2. 缺地址：不能派单
        if not (order.get("address") or "").strip():
            conn.execute(
                """INSERT INTO outbound_orders
                   (order_id, customer, product, category, qty, unit_price, total_amount,
                    warehouse, route, address, stock_available, status, source, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '待补地址', 'ERP', ?)""",
                (order_id, order.get("customer", ""), product,
                 category, qty, unit_price, total,
                 order.get("warehouse", "主仓"), route,
                 "", current, now()),
            )
            log(conn, order_id, "拦截-缺地址", "地址为空，不能派单，等补地址")
            conn.commit()
            return {"ok": False, "reason": "缺地址", "delivery_id": None}

        # 3. 缺货：要的数量 > 当前库存，不能派单
        if qty > current:
            conn.execute(
                """INSERT INTO outbound_orders
                   (order_id, customer, product, category, qty, unit_price, total_amount,
                    warehouse, route, address, stock_available, status, source, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '缺货待补', 'ERP', ?)""",
                (order_id, order.get("customer", ""), product,
                 category, qty, unit_price, total,
                 order.get("warehouse", "主仓"), route,
                 order.get("address", ""), current, now()),
            )
            log(conn, order_id, "拦截-缺货",
                f"要 {qty} 件，库存只有 {current} 件")
            conn.commit()
            return {"ok": False, "reason": "缺货", "delivery_id": None}

        # 4. 正常：先派司机（没司机就不出库、不扣库存），再扣库存、入库、生成配送单
        driver_id = assign_driver(conn, route)
        if driver_id is None:
            log(conn, order_id, "拒绝-无司机", f"路线“{route}”暂时没有在岗司机")
            conn.commit()
            return {"ok": False, "reason": "没有可派的司机", "delivery_id": None}
        remaining = current - qty
        conn.execute(
            "UPDATE stock SET current_stock = ? WHERE product = ?",
            (remaining, product),
        )
        conn.execute(
            """INSERT INTO outbound_orders
               (order_id, customer, product, category, qty, unit_price, total_amount,
                warehouse, route, address, stock_available, status, source, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '已派单', 'ERP', ?)""",
            (order_id, order.get("customer", ""), product,
             category, qty, unit_price, total,
             order.get("warehouse", "主仓"), route,
             order.get("address", ""), remaining, now()),
        )
        delivery_id = "D-" + order_id
        conn.execute(
            """INSERT INTO deliveries
               (delivery_id, order_id, driver_id, route, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, '出库', ?, ?)""",
            (delivery_id, order_id, driver_id, route, now(), now()),
        )
        log(conn, order_id, "自动派单",
            f"生成配送单 {delivery_id}，派给司机 {driver_id}（{route}），库存 {current} -> {remaining}")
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
