"""建 Project 2 示例数据库 project2.db。

跑法：python build_data.py
会删掉旧的 project2.db，重新建 5 张表，写入示例数据。

示例数据（全部是示例，不是真实公司）：
- ERP 出库单 13 行，其中 O2005 出现 2 次（重复），去重后 12 笔唯一订单。
- 司机 4 人，路线 3 条：A线-市区（张师傅、陈师傅）、B线-城东（李师傅）、C线-城西（王师傅）。
- 缺地址 2 笔：O2008、O2010，不能派单。
- 缺货 1 笔：O2011 要 10 件，库存只有 4 件，不能派单。
- 能自动派单 9 笔，生成 9 张配送单，初始状态：出库 3 / 配送中 3 / 已签收 3。
- 库存表 stock 按商品去重：初始库存合计 252 件（饮料 87、食品 83、家电 22、日用品 60）；
  9 笔出库扣完后当前库存合计 163 件（饮料 57、食品 53、家电 14、日用品 39）。
"""
import os
import sqlite3
from sync import init_db, sync_erp_order, connect, log, now

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR, "project2.db")

# 司机（示例）
DRIVERS = [
    ("D01", "张师傅", "13800000001", "A线-市区"),
    ("D02", "李师傅", "13800000002", "B线-城东"),
    ("D03", "王师傅", "13800000003", "C线-城西"),
    ("D04", "陈师傅", "13800000004", "A线-市区"),
]

# ERP 出库单（示例）。O2005 故意写 2 行，模拟 ERP 重复推送。
ERP_ORDERS = [
    dict(order_id="O2001", customer="示例超市A", product="矿泉水24瓶装", category="饮料",
         qty=20, unit_price=12, route="A线-市区", address="市区中山路1号", stock_available=50),
    dict(order_id="O2002", customer="示例便利店B", product="方便面整箱", category="食品",
         qty=15, unit_price=25, route="B线-城东", address="城东解放路2号", stock_available=30),
    dict(order_id="O2003", customer="示例电器行C", product="电饭煲", category="家电",
         qty=5, unit_price=899, route="C线-城西", address="城西建设路3号", stock_available=10),
    dict(order_id="O2004", customer="示例超市D", product="可乐24罐装", category="饮料",
         qty=10, unit_price=15, route="A线-市区", address="市区人民路4号", stock_available=25),
    dict(order_id="O2005", customer="示例便利店E", product="饼干整箱", category="食品",
         qty=8, unit_price=30, route="B线-城东", address="城东和平路5号", stock_available=20),
    # 下面这行就是重复推送：和上一行 order_id 完全相同
    dict(order_id="O2005", customer="示例便利店E", product="饼干整箱", category="食品",
         qty=8, unit_price=30, route="B线-城东", address="城东和平路5号", stock_available=20),
    dict(order_id="O2006", customer="示例日用店F", product="洗衣液", category="日用品",
         qty=12, unit_price=18, route="C线-城西", address="城西光明路6号", stock_available=40),
    dict(order_id="O2007", customer="示例电器行G", product="空气炸锅", category="家电",
         qty=3, unit_price=1299, route="A线-市区", address="市区中山路7号", stock_available=8),
    dict(order_id="O2008", customer="示例便利店H", product="牛奶整箱", category="食品",
         qty=6, unit_price=22, route="B线-城东", address="", stock_available=15),
    dict(order_id="O2009", customer="示例日用店I", product="纸巾整箱", category="日用品",
         qty=9, unit_price=20, route="C线-城西", address="城西建设路9号", stock_available=20),
    dict(order_id="O2010", customer="示例超市J", product="果汁24瓶装", category="饮料",
         qty=4, unit_price=12, route="A线-市区", address="", stock_available=12),
    dict(order_id="O2011", customer="示例电器行K", product="微波炉", category="家电",
         qty=10, unit_price=599, route="B线-城东", address="城东解放路11号", stock_available=4),
    dict(order_id="O2012", customer="示例便利店L", product="薯片整箱", category="食品",
         qty=7, unit_price=28, route="A线-市区", address="市区人民路12号", stock_available=18),
]

# 初始配送状态（示例）：出库 3 / 配送中 3 / 已签收 3
INITIAL_STATUS = {
    "O2001": "出库", "O2004": "出库", "O2009": "出库",
    "O2002": "配送中", "O2006": "配送中", "O2012": "配送中",
    "O2003": "已签收", "O2005": "已签收", "O2007": "已签收",
}


def seed_stock_table(db_path):
    """按商品去重建 stock 表：初始库存 = 当前库存 = 第一次出现的订单给的库存。

    注意：O2005 出现 2 次，只取第一次，饼干只记 1 行 20 件，
    所以 stock 表一共 12 个商品，不是 13 行。
    """
    seen = {}
    for o in ERP_ORDERS:
        if o["product"] not in seen:
            seen[o["product"]] = o
    conn = connect(db_path)
    for product, o in seen.items():
        conn.execute(
            "INSERT OR IGNORE INTO stock (product, category, initial_stock, current_stock)"
            " VALUES (?, ?, ?, ?)",
            (product, o["category"], int(o["stock_available"]), int(o["stock_available"])),
        )
    conn.commit()
    conn.close()


def main(db_path=None):
    """建库。db_path 不传就用项目里的 project2.db；测试可以传一个临时库。"""
    db = db_path or DB
    if os.path.exists(db):
        os.remove(db)
    init_db(db)
    conn = connect(db)
    for driver_id, name, phone, route in DRIVERS:
        conn.execute(
            "INSERT INTO drivers (driver_id, name, phone, route, status) VALUES (?, ?, ?, ?, '在岗')",
            (driver_id, name, phone, route),
        )
    conn.commit()
    conn.close()

    seed_stock_table(db)

    # 一笔一笔走同步逻辑：去重、拦缺地址、拦缺货、自动派单、扣库存
    results = [sync_erp_order(db, o) for o in ERP_ORDERS]

    # 把初始状态调成上面那张表（模拟这 9 单已经跑了一段时间）
    conn = connect(db)
    for order_id, status in INITIAL_STATUS.items():
        conn.execute(
            "UPDATE deliveries SET status = ?, updated_at = ? WHERE order_id = ?",
            (status, now(), order_id),
        )
        if status != "出库":
            log(conn, order_id, "初始状态", f"示例初始状态设为{status}")
    conn.commit()
    conn.close()

    ok = sum(1 for r in results if r["ok"])
    print(f"ERP 行数：{len(ERP_ORDERS)}，唯一订单：12，自动派单成功：{ok} 笔")
    print(f"缺地址拦截：2 笔（O2008、O2010），缺货拦截：1 笔（O2011），重复拦截：1 行（O2005）")
    print(f"已生成 {db}")


if __name__ == "__main__":
    main()
