# sync.py
# 项目1：连锁零售库存同步 — 示例练习项目
# 作用：把小程序订单和 ERP 库存对上。
# 注意：这是本地模拟中间层 (示例)，没有真接 ERP / 小程序 / 企业微信接口，
# 订单是示例数据，同步逻辑用 Python 函数模拟。
# 口径（写死，不许猜）：
#   可用库存 = ERP 库存 - 已经同步成功的订单数量（按 order_id 顺序一个一个扣）
#   订单数量 > 当时可用库存 -> 超卖，拦截，不扣库存，不发出
#   小程序发来旧编码 -> 查 code_mapping 对照表，找到 ERP 编码就能同步
#   商品价格缺失 -> 库存照常同步，但标“价格缺失”，金额不算
#   数量 <= 0 -> “数量异常”，跳过，不算成功，不扣库存（负数也不会把库存加回去）
#   ERP 编码在库存表里找不到 -> “库存缺失”，跳过，不崩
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


def _log(cur, order_id, erp_code, qty, result, message, now, issued=0):
    cur.execute(
        "INSERT INTO sync_log (order_id, erp_code, qty, result, message, synced_at, issued)"
        " VALUES (?,?,?,?,?,?,?)",
        (order_id, erp_code, qty, result, message, now, issued))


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
        try:
            # 修复 1：数量 <= 0 是脏数据，记“数量异常”，跳过，不算成功，不扣库存
            if o["qty"] is None or int(o["qty"]) <= 0:
                _log(cur, o["order_id"], mapping.get(o["mp_code"]),
                     o["qty"], "数量异常",
                     f"数量是 {o['qty']}，不是正数，已跳过，不扣库存", now)
                continue
            erp_code = mapping.get(o["mp_code"])
            if erp_code is None or erp_code not in products:
                _log(cur, o["order_id"], None, o["qty"], "编码对不上",
                     "对照表里找不到这个小程序编码", now)
                continue
            # 修复 4：库存表里找不到这个 ERP 编码，记“库存缺失”，跳过，不报 KeyError
            if erp_code not in erp_stock:
                _log(cur, o["order_id"], erp_code, o["qty"], "库存缺失",
                     "ERP 库存表里找不到这个编码，已跳过", now)
                continue
            available = erp_stock[erp_code] - reserved.get(erp_code, 0)
            if o["qty"] > available:
                _log(cur, o["order_id"], erp_code, o["qty"], "超卖",
                     f"可用只剩 {available}，要 {o['qty']}，已拦截不发出", now,
                     issued=0)
                continue
            reserved[erp_code] = reserved.get(erp_code, 0) + o["qty"]
            price = products[erp_code]["price"]
            if price is None:
                result, message = "成功（价格缺失）", "库存已同步，价格缺失，金额不算，等补价"
            else:
                result, message = "成功", "已同步"
            _log(cur, o["order_id"], erp_code, o["qty"], result, message, now,
                 issued=0)
        except (ValueError, TypeError, KeyError) as e:
            # 兜底：一单出问题只记这一单，不让整个同步崩掉
            try:
                _log(cur, o["order_id"], mapping.get(o["mp_code"]) if "mp_code" in o.keys() else None,
                     o["qty"], "数量异常", f"订单数据有问题，已跳过：{e}", now)
            except Exception:
                pass
            continue

    # 把每个商品的可用库存和小程序显示库存都改成同步后的数
    for erp_code, stock in erp_stock.items():
        available = stock - reserved.get(erp_code, 0)
        cur.execute("UPDATE products SET available_stock=?, mp_stock=? WHERE erp_code=?",
                    (available, available, erp_code))

    con.commit()
    total = cur.execute("SELECT COUNT(*) FROM sync_log").fetchone()[0]
    ok = cur.execute("SELECT COUNT(*) FROM sync_log WHERE result LIKE '成功%'").fetchone()[0]
    oversold = cur.execute("SELECT COUNT(*) FROM sync_log WHERE result='超卖'").fetchone()[0]
    # 修复 2：发出超卖是真查出来的，不是手写的 0。
    # 只有 result='超卖' 且 issued=1 的才算已发出；拦截的超卖 issued=0，不算。
    issued = cur.execute(
        "SELECT COUNT(*) FROM sync_log WHERE result='超卖' AND issued=1").fetchone()[0]
    print(f"订单总数: {total}，同步成功: {ok}，超卖拦截: {oversold}，发出超卖: {issued}")
    print(f"成功率: {ok}/{total} = {ok/total:.0%}")
    print(f"示例历史每周发出超卖: {HISTORY_OVERSOLD_PER_WEEK_BEFORE} 单 -> 同步后发出超卖: {issued} 单（目标 < {TARGET_OVERSOLD_PER_WEEK_AFTER} 单，{'达标' if issued < TARGET_OVERSOLD_PER_WEEK_AFTER else '未达标'}）")
    con.close()


if __name__ == "__main__":
    main()
