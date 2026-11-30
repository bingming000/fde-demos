# build_data.py
# 项目1：连锁零售库存同步 — 示例练习项目，不是真实业务数据
# 作用：从零建一个 SQLite 库 project1.db，里面放示例商品、ERP 库存、小程序订单。
# 所有数据都是“示例”，不要当成真实公司的数。
import os
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "project1.db")

# 15 个示例商品：名字、ERP 编码、小程序编码、价格、分类、小程序原来显示的库存（旧的、不准的）
PRODUCTS = [
    ("P001", "苹果 500g",     "ERP-A001", "MP-A001", 12.9, "水果", 100),
    ("P002", "香蕉 500g",     "ERP-A002", "MP-A002", 8.9,  "水果", 80),
    ("P003", "牛奶 1L",       "ERP-B001", "MP-B001", 15.5, "乳品", 50),
    ("P004", "鸡蛋 10枚",     "ERP-B002", "MP-B002", 18.0, "乳品", 60),
    ("P005", "大米 5kg",      "ERP-C001", "MP-C001", 39.9, "粮油", 30),
    ("P006", "面粉 5kg",      "ERP-C002", "MP-C002", 29.9, "粮油", 40),
    ("P007", "番茄 500g",     "ERP-D001", "MP-D001", 6.9,  "蔬菜", 35),
    ("P008", "黄瓜 500g",     "ERP-D002", "MP-D002", 5.9,  "蔬菜", 70),
    ("P009", "猪肉 500g",     "ERP-E001", "MP-E001", 28.0, "肉类", 25),
    ("P010", "鸡肉 500g",     "ERP-E002", "MP-E002", 22.0, "肉类", 35),
    ("P011", "可乐 330ml",    "ERP-F001", "MP-F001", 3.5,  "饮料", 200),
    ("P012", "矿泉水 500ml",  "ERP-F002", "MP-F002", 2.0,  "饮料", 300),
    ("P013", "面包 400g",     "ERP-G001", "MP-G001", 9.9,  "烘焙", 28),
    ("P014", "酸奶 200ml",    "ERP-G002", "MP-G002", 4.5,  "乳品", 90),
    ("P015", "方便面 1袋",    "ERP-H001", "MP-H001", None, "速食", 45),  # 价格缺失（示例）
]

# ERP 里的真库存（以 ERP 为准）
ERP_STOCK = [
    ("ERP-A001", 100), ("ERP-A002", 80), ("ERP-B001", 50), ("ERP-B002", 60),
    ("ERP-C001", 30),  ("ERP-C002", 40), ("ERP-D001", 20), ("ERP-D002", 70),
    ("ERP-E001", 25),  ("ERP-E002", 35), ("ERP-F001", 200), ("ERP-F002", 300),
    ("ERP-G001", 15),  ("ERP-G002", 90), ("ERP-H001", 45),
]

# 编码对照表：小程序发来的旧编码 -> ERP 编码
# 正常商品：小程序编码 = 商品表里的小程序编码；下面 2 行是“编码对不上”的示例，
# 小程序发的是旧编码 MP-D01 / MP-G01，靠这张表才能找到 ERP 商品。
CODE_MAPPING = [
    ("MP-A001", "ERP-A001"), ("MP-A002", "ERP-A002"),
    ("MP-B001", "ERP-B001"), ("MP-B002", "ERP-B002"),
    ("MP-C001", "ERP-C001"), ("MP-C002", "ERP-C002"),
    ("MP-D001", "ERP-D001"), ("MP-D01", "ERP-D001"),   # 番茄：旧编码
    ("MP-D002", "ERP-D002"),
    ("MP-E001", "ERP-E001"), ("MP-E002", "ERP-E002"),
    ("MP-F001", "ERP-F001"), ("MP-F002", "ERP-F002"),
    ("MP-G001", "ERP-G001"), ("MP-G01", "ERP-G001"),   # 面包：旧编码
    ("MP-G002", "ERP-G002"), ("MP-H001", "ERP-H001"),
]

# 20 个示例小程序订单（按 order_id 顺序处理）
# 超卖 3 单：O2008 番茄、O2013 面包、O2020 大米
# 编码对不上 2 单：O2003 番茄旧编码、O2006 面包旧编码（映射后都能同步成功）
# 价格缺失 1 单：O2010 方便面（库存能同步，但金额算不出来，要标出来）
ORDERS = [
    ("O2001", "MP-A001", 5,  "2026-11-23"),
    ("O2002", "MP-B001", 10, "2026-11-23"),
    ("O2003", "MP-D01",  8,  "2026-11-23"),  # 编码对不上示例 1
    ("O2004", "MP-F001", 20, "2026-11-23"),
    ("O2005", "MP-C001", 5,  "2026-11-24"),
    ("O2006", "MP-G01",  6,  "2026-11-24"),  # 编码对不上示例 2
    ("O2007", "MP-D001", 10, "2026-11-24"),
    ("O2008", "MP-D001", 5,  "2026-11-24"),  # 超卖示例 1：番茄只剩 2，买 5
    ("O2009", "MP-A002", 10, "2026-11-25"),
    ("O2010", "MP-H001", 3,  "2026-11-25"),  # 价格缺失示例
    ("O2011", "MP-E001", 5,  "2026-11-25"),
    ("O2012", "MP-G001", 8,  "2026-11-26"),
    ("O2013", "MP-G001", 5,  "2026-11-26"),  # 超卖示例 2：面包只剩 1，买 5
    ("O2014", "MP-B002", 12, "2026-11-26"),
    ("O2015", "MP-C002", 8,  "2026-11-27"),
    ("O2016", "MP-E002", 7,  "2026-11-27"),
    ("O2017", "MP-F002", 30, "2026-11-27"),
    ("O2018", "MP-G002", 15, "2026-11-28"),
    ("O2019", "MP-D002", 20, "2026-11-28"),
    ("O2020", "MP-C001", 30, "2026-11-28"),  # 超卖示例 3：大米只剩 25，买 30
]


def main():
    if os.path.exists(DB):
        os.remove(DB)
    con = sqlite3.connect(DB)
    cur = con.cursor()

    cur.execute("""CREATE TABLE products (
        product_id TEXT PRIMARY KEY, name TEXT, erp_code TEXT,
        mp_code TEXT, price REAL, category TEXT,
        mp_stock INTEGER, available_stock INTEGER, mp_stock_before INTEGER)""")
    cur.execute("""CREATE TABLE erp_stock (
        erp_code TEXT PRIMARY KEY, stock_qty INTEGER)""")
    cur.execute("""CREATE TABLE code_mapping (
        mp_code TEXT PRIMARY KEY, erp_code TEXT)""")
    cur.execute("""CREATE TABLE miniprogram_orders (
        order_id TEXT PRIMARY KEY, mp_code TEXT, qty INTEGER, order_date TEXT)""")
    cur.execute("""CREATE TABLE sync_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, erp_code TEXT,
        qty INTEGER, result TEXT, message TEXT, synced_at TEXT,
        issued INTEGER NOT NULL DEFAULT 0)""")
    # issued: 0 = 没发出（超卖被拦截 / 正常同步），1 = 已发出。
    # 同步只拦截超卖、从不发出超卖，所以正常情况下 issued 全是 0；
    # KPI“发出超卖”要真查这一列，不能手写 0。

    for p in PRODUCTS:
        # 建库时 available_stock 先填 ERP 库存，sync.py 跑完后会改成扣掉订单后的可用数
        erp_qty = dict(ERP_STOCK)[p[2]]
        cur.execute("INSERT INTO products VALUES (?,?,?,?,?,?,?,?,?)",
                    (p[0], p[1], p[2], p[3], p[4], p[5], p[6], erp_qty, p[6]))
    cur.executemany("INSERT INTO erp_stock VALUES (?,?)", ERP_STOCK)
    cur.executemany("INSERT INTO code_mapping VALUES (?,?)", CODE_MAPPING)
    cur.executemany("INSERT INTO miniprogram_orders VALUES (?,?,?,?)", ORDERS)

    con.commit()
    print("商品:", cur.execute("SELECT COUNT(*) FROM products").fetchone()[0])
    print("订单:", cur.execute("SELECT COUNT(*) FROM miniprogram_orders").fetchone()[0])
    print("对照表:", cur.execute("SELECT COUNT(*) FROM code_mapping").fetchone()[0])
    print("已建库:", DB)
    con.close()


if __name__ == "__main__":
    main()
