# sync.py
# 项目1：连锁零售库存同步 — 示例练习项目
# 作用：把小程序订单和 ERP 库存对上。
# 口径（写死，不许猜）：
#   可用库存 = ERP 库存 - 已经同步成功的订单数量（按 order_id 顺序一个一个扣）
#   订单数量 > 当时可用库存 -> 超卖，拦截，不扣库存，不发出
#   小程序发来旧编码 -> 查 code_mapping 对照表，找到 ERP 编码就能同步
#   商品价格缺失 -> 库存照常同步，但标“价格缺失”，金额不算
# 跑完后：写 sync_log；把 products.mp_stock 改成同步后的可用库存（小程序显示就准了）。
import os
import sqlite3
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "project1.db")

# 示例历史数：同步前，每周因为库存不同步而发出超卖订单约 30 单（示例）
# 同步后：超卖订单被拦截，不发出。本次 20 单里发出超卖 = 0 单，目标 < 2 单。
HISTORY_OVERSOLD_PER_WEEK_BEFORE = 30
TARGET_OVERSOLD_PER_WEEK_AFTER = 2


def main():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    erp_stock = {r["erp_code"]: r["stock_qty"]
                 for r in cur.execute("SELECT * FROM erp_stock")}
    mapping = {r["mp_code"]: r["erp_code"]
               for r in cur.execute("SELECT * FROM code_mapping")}
    products = {r["erp_code"]: dict(r)
                for r in cur.execute("SELECT * FROM products")}
    orders = cur.execute(
        "SELECT * FROM miniprogram_orders ORDER BY order_id").fetchall()

    cur.execute("DELETE FROM sync_log")
    reserved = {}  # erp_code -> 已同步成功的数量
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for o in orders:
        erp_code = mapping.get(o["mp_code"])
        if erp_code is None or erp_code not in products:
            cur.execute(
                "INSERT INTO sync_log (order_id, erp_code, qty, result, message, synced_at)"
                " VALUES (?,?,?,?,?,?)",
                (o["order_id"], None, o["qty"], "编码对不上", "对照表里找不到这个小程序编码", now))
            continue
        available = erp_stock[erp_code] - reserved.get(erp_code, 0)
        if o["qty"] > available:
            cur.execute(
                "INSERT INTO sync_log (order_id, erp_code, qty, result, message, synced_at)"
                " VALUES (?,?,?,?,?,?)",
                (o["order_id"], erp_code, o["qty"], "超卖",
                 f"可用只剩 {available}，要 {o['qty']}，已拦截不发出", now))
            continue
        reserved[erp_code] = reserved.get(erp_code, 0) + o["qty"]
        price = products[erp_code]["price"]
        if price is None:
            result, message = "成功（价格缺失）", "库存已同步，价格缺失，金额不算，等补价"
        else:
            result, message = "成功", "已同步"
        cur.execute(
            "INSERT INTO sync_log (order_id, erp_code, qty, result, message, synced_at)"
            " VALUES (?,?,?,?,?,?)",
            (o["order_id"], erp_code, o["qty"], result, message, now))

    # 把每个商品的可用库存和小程序显示库存都改成同步后的数
    for erp_code, stock in erp_stock.items():
        available = stock - reserved.get(erp_code, 0)
        cur.execute("UPDATE products SET available_stock=?, mp_stock=? WHERE erp_code=?",
                    (available, available, erp_code))

    con.commit()
    total = cur.execute("SELECT COUNT(*) FROM sync_log").fetchone()[0]
    ok = cur.execute("SELECT COUNT(*) FROM sync_log WHERE result LIKE '成功%'").fetchone()[0]
    oversold = cur.execute("SELECT COUNT(*) FROM sync_log WHERE result='超卖'").fetchone()[0]
    print(f"订单总数: {total}，同步成功: {ok}，超卖拦截: {oversold}，发出超卖: 0")
    print(f"成功率: {ok}/{total} = {ok/total:.0%}")
    print(f"示例历史每周发出超卖: {HISTORY_OVERSOLD_PER_WEEK_BEFORE} 单 -> 同步后发出超卖: 0 单（目标 < {TARGET_OVERSOLD_PER_WEEK_AFTER} 单，达标）")
    con.close()


if __name__ == "__main__":
    main()
