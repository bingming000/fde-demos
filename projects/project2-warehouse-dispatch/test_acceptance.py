"""Project 2 验收测试：14 条，全过才算数。

跑法：python build_data.py，再跑 python test_acceptance.py
（也可以只跑 python test_acceptance.py：测试自己在临时库里重建一份
干净数据再测，不读正式库。看板点了多少模拟单，都不会把测试打坏；
测试自己的写操作也不会污染正式库。）
"""
import os
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sync import sync_erp_order, advance_delivery, kpi  # noqa: E402
from build_data import main as build_main  # noqa: E402

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "project2.db")

passed, failed = 0, 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"通过 {name} {detail}")
    else:
        failed += 1
        print(f"失败 {name} {detail}")


def fresh_db(src):
    """复制一份库到临时文件，供写操作测试用。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    shutil.copy(src, tmp.name)
    return tmp.name


def q(db, sql, args=()):
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, args).fetchall()
    finally:
        conn.close()


def main():
    # 在临时库里重建一份干净数据，所有测试都读它，不碰正式库
    tmp_build = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_build.close()
    read_db = tmp_build.name
    build_main(read_db)

    # T1：唯一订单 12 笔
    n = q(read_db, "SELECT COUNT(*) c FROM outbound_orders")[0]["c"]
    check("T1 唯一订单=12", n == 12, f"（实际 {n}）")

    # T2：配送单 9 张
    n = q(read_db, "SELECT COUNT(*) c FROM deliveries")[0]["c"]
    check("T2 配送单=9", n == 9, f"（实际 {n}）")

    # T3：重复 O2005 只有 1 张配送单
    n = q(read_db, "SELECT COUNT(*) c FROM deliveries WHERE order_id='O2005'")[0]["c"]
    check("T3 重复 O2005 只 1 张配送单", n == 1, f"（实际 {n}）")

    # T4：缺地址 O2008、O2010 没有配送单
    n = q(read_db, "SELECT COUNT(*) c FROM deliveries WHERE order_id IN ('O2008','O2010')")[0]["c"]
    st = {r["order_id"]: r["status"] for r in q(read_db, "SELECT order_id, status FROM outbound_orders WHERE order_id IN ('O2008','O2010')")}
    check("T4 缺地址 2 笔无配送单且状态待补地址", n == 0 and st == {"O2008": "待补地址", "O2010": "待补地址"}, f"（配送单 {n}，状态 {st}）")

    # T5：缺货 O2011 没有配送单
    n = q(read_db, "SELECT COUNT(*) c FROM deliveries WHERE order_id='O2011'")[0]["c"]
    st = q(read_db, "SELECT status FROM outbound_orders WHERE order_id='O2011'")[0]["status"]
    check("T5 缺货 O2011 无配送单且状态缺货待补", n == 0 and st == "缺货待补", f"（配送单 {n}，状态 {st}）")

    # T6：按路线派司机正确
    d = {r["order_id"]: r["driver_id"] for r in q(read_db, "SELECT order_id, driver_id FROM deliveries")}
    check("T6 按路线派司机", d.get("O2001") == "D01" and d.get("O2002") == "D02" and d.get("O2003") == "D03",
          f"（O2001={d.get('O2001')}，O2002={d.get('O2002')}，O2003={d.get('O2003')}）")

    # T7：KPI 各状态 3 笔
    k = kpi(read_db)
    check("T7 KPI 出库/配送中/已签收各 3 笔", (k["pending"], k["in_transit"], k["signed"]) == (3, 3, 3), f"（{k}）")

    # T8：自动派单率 75.0%
    check("T8 自动派单率 75.0%", k["auto_rate_pct"] == 75.0, f"（实际 {k['auto_rate_pct']}%）")

    # T9：可派单金额合计 9989 元（手算第 5 条）
    total = q(read_db, """SELECT SUM(total_amount) s FROM outbound_orders
                     WHERE order_id IN (SELECT order_id FROM deliveries)""")[0]["s"]
    check("T9 可派单金额合计 9989 元", total == 9989, f"（实际 {total}）")

    # T10：库存从 stock 表算（按商品去重）：初始 饮料87 / 食品83 / 家电22 / 日用品60；
    # 9 笔出库扣完后当前 饮料57 / 食品53 / 家电14 / 日用品39
    init_cat = {r["category"]: r["s"] for r in q(read_db, "SELECT category, SUM(initial_stock) s FROM stock GROUP BY category")}
    cur_cat = {r["category"]: r["s"] for r in q(read_db, "SELECT category, SUM(current_stock) s FROM stock GROUP BY category")}
    check("T10 品类库存合计正确", init_cat == {"饮料": 87, "食品": 83, "家电": 22, "日用品": 60}
          and cur_cat == {"饮料": 57, "食品": 53, "家电": 14, "日用品": 39},
          f"（初始 {init_cat}，当前 {cur_cat}）")

    # T11：新 ERP 订单能自动派单 + 记日志 + 扣库存（写操作，用临时复制库）
    tmp = fresh_db(read_db)
    r = sync_erp_order(tmp, dict(order_id="O2099", customer="示例测试店", product="矿泉水24瓶装",
                                 category="饮料", qty=5, unit_price=12, route="A线-市区",
                                 address="市区测试路1号", stock_available=20))
    n = q(tmp, "SELECT COUNT(*) c FROM deliveries WHERE order_id='O2099'")[0]["c"]
    lg = q(tmp, "SELECT COUNT(*) c FROM dispatch_log WHERE order_id='O2099' AND action='自动派单'")[0]["c"]
    stock_after = q(tmp, "SELECT current_stock FROM stock WHERE product='矿泉水24瓶装'")[0]["current_stock"]
    row_stock = q(tmp, "SELECT stock_available FROM outbound_orders WHERE order_id='O2099'")[0]["stock_available"]
    check("T11 新订单自动派单+记日志+扣库存", r["ok"] and r["delivery_id"] == "D-O2099" and n == 1 and lg == 1
          and stock_after == 25 and row_stock == 25,
          f"（{r}，矿泉水库存 30→{stock_after}）")

    # T12：重复 / 缺地址 / 缺货的新订单都被拒绝（写操作，用临时库）；
    # 数量 -5、0、"abc" 和路线 "Z线-火星" 也都要被拒绝，不生成配送单、不写订单行
    r1 = sync_erp_order(tmp, dict(order_id="O2099", customer="示例测试店", product="矿泉水",
                                  category="饮料", qty=1, unit_price=12, route="A线-市区",
                                  address="市区测试路1号", stock_available=20))
    r2 = sync_erp_order(tmp, dict(order_id="O2098", customer="示例测试店", product="牛奶",
                                  category="食品", qty=1, unit_price=22, route="B线-城东",
                                  address="", stock_available=20))
    r3 = sync_erp_order(tmp, dict(order_id="O2097", customer="示例测试店", product="微波炉",
                                  category="家电", qty=9, unit_price=599, route="B线-城东",
                                  address="城东测试路1号", stock_available=2))
    r4 = sync_erp_order(tmp, dict(order_id="O2096", customer="示例测试店", product="矿泉水24瓶装",
                                  category="饮料", qty=-5, unit_price=12, route="A线-市区",
                                  address="市区测试路1号", stock_available=20))
    r5 = sync_erp_order(tmp, dict(order_id="O2095", customer="示例测试店", product="矿泉水24瓶装",
                                  category="饮料", qty=0, unit_price=12, route="A线-市区",
                                  address="市区测试路1号", stock_available=20))
    r6 = sync_erp_order(tmp, dict(order_id="O2094", customer="示例测试店", product="矿泉水24瓶装",
                                  category="饮料", qty="abc", unit_price=12, route="A线-市区",
                                  address="市区测试路1号", stock_available=20))
    r7 = sync_erp_order(tmp, dict(order_id="O2093", customer="示例测试店", product="测试商品",
                                  category="食品", qty=5, unit_price=10, route="Z线-火星",
                                  address="火星路1号", stock_available=20))
    bad_deliveries = q(tmp, "SELECT COUNT(*) c FROM deliveries WHERE order_id IN ('O2096','O2095','O2094','O2093')")[0]["c"]
    bad_orders = q(tmp, "SELECT COUNT(*) c FROM outbound_orders WHERE order_id IN ('O2096','O2095','O2094','O2093')")[0]["c"]
    check("T12 重复/缺地址/缺货/数量异常/路线异常都被拒绝", (not r1["ok"] and r1["reason"] == "重复出库单"
          and not r2["ok"] and r2["reason"] == "缺地址"
          and not r3["ok"] and r3["reason"] == "缺货"
          and not r4["ok"] and r4["reason"] == "数量必须是正数"
          and not r5["ok"] and r5["reason"] == "数量必须是正数"
          and not r6["ok"] and r6["reason"] == "数量或单价不是数字"
          and not r7["ok"] and r7["reason"] == "没有这条路线的司机"
          and bad_deliveries == 0 and bad_orders == 0),
          f"（{r1['reason']} / {r2['reason']} / {r3['reason']} / {r4['reason']} / {r5['reason']} / {r6['reason']} / {r7['reason']}）")

    # T13：推进状态 出库 -> 配送中 -> 已签收，再推不动
    a1 = advance_delivery(tmp, "D-O2099")
    a2 = advance_delivery(tmp, "D-O2099")
    a3 = advance_delivery(tmp, "D-O2099")
    check("T13 推进状态两步到签收、第三次不动",
          (a1["from"], a1["to"]) == ("出库", "配送中")
          and (a2["from"], a2["to"]) == ("配送中", "已签收")
          and a3["ok"] is False, f"（{a1} / {a2} / {a3}）")

    # T14：司机 4 人、路线 3 条
    nd = q(read_db, "SELECT COUNT(*) c FROM drivers")[0]["c"]
    nr = q(read_db, "SELECT COUNT(DISTINCT route) c FROM drivers")[0]["c"]
    check("T14 司机 4 人、路线 3 条", nd == 4 and nr == 3, f"（司机 {nd} 人，路线 {nr} 条）")

    print(f"\n共 {passed + failed} 条，通过 {passed} 条，失败 {failed} 条")
    if failed:
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
