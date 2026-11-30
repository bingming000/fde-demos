# test_acceptance.py
# 项目1验收测试：用手算答案去查数据库，数字对不上就报错。
# 修复：测试不在真库上跑，而是在临时目录里重建一份干净库再查
# （把 build_data.py + sync.py 复制到临时目录里跑），
# 所以看板里点了“模拟下单”也不会把 T2/T3/T10 搞坏。
# 只复制 .py 文件跑测试，不改真库；临时目录跑完自动删掉。
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))

passed = failed = 0


def check(name, got, want):
    global passed, failed
    if got == want:
        passed += 1
        print(f"通过 {name}: {got}")
    else:
        failed += 1
        print(f"失败 {name}: 得到 {got}，想要 {want}")


def main():
    for f in ("build_data.py", "sync.py"):
        if not os.path.exists(os.path.join(BASE, f)):
            print(f"没找到 {f}")
            sys.exit(1)
    # 在临时目录里重建一份干净库，真库不动
    with tempfile.TemporaryDirectory() as td:
        for f in ("build_data.py", "sync.py"):
            shutil.copy(os.path.join(BASE, f), os.path.join(td, f))
        for step in ("build_data.py", "sync.py"):
            r = subprocess.run([sys.executable, step], cwd=td,
                               capture_output=True, text=True)
            if r.returncode != 0:
                print(f"重建数据失败：{step}\n{r.stdout}\n{r.stderr}")
                sys.exit(1)
        test_db = os.path.join(td, "project1.db")
        con = sqlite3.connect(test_db)
        cur = con.cursor()

        # T1：商品 15 个
        check("T1 商品数", cur.execute("SELECT COUNT(*) FROM products").fetchone()[0], 15)
        # T2：订单 20 单
        check("T2 订单数", cur.execute("SELECT COUNT(*) FROM miniprogram_orders").fetchone()[0], 20)
        # T3：同步日志 20 行（每单 1 行）
        check("T3 同步日志行数", cur.execute("SELECT COUNT(*) FROM sync_log").fetchone()[0], 20)
        # T4：超卖正好 3 单，且就是 O2008 / O2013 / O2020
        rows = [r[0] for r in cur.execute(
            "SELECT order_id FROM sync_log WHERE result='超卖' ORDER BY order_id")]
        check("T4 超卖订单", rows, ["O2008", "O2013", "O2020"])
        # T5：番茄可用库存 = 20 - 8 - 10 = 2
        check("T5 番茄可用库存", cur.execute(
            "SELECT available_stock FROM products WHERE product_id='P007'").fetchone()[0], 2)
        # T6：面包可用库存 = 15 - 6 - 8 = 1
        check("T6 面包可用库存", cur.execute(
            "SELECT available_stock FROM products WHERE product_id='P013'").fetchone()[0], 1)
        # T7：大米可用库存 = 30 - 5 = 25（O2020 超卖没扣）
        check("T7 大米可用库存", cur.execute(
            "SELECT available_stock FROM products WHERE product_id='P005'").fetchone()[0], 25)
        # T8：编码对不上 2 单都映射成功（O2003、O2006 在日志里是成功）
        rows = [r[0] for r in cur.execute(
            "SELECT order_id FROM sync_log WHERE order_id IN ('O2003','O2006') AND result LIKE '成功%' ORDER BY order_id")]
        check("T8 旧编码映射成功", rows, ["O2003", "O2006"])
        # T9：价格缺失只有 1 单 O2010，且库存照常扣了（45 - 3 = 42）
        check("T9 价格缺失订单数", cur.execute(
            "SELECT COUNT(*) FROM sync_log WHERE result='成功（价格缺失）'").fetchone()[0], 1)
        check("T9b 方便面可用库存", cur.execute(
            "SELECT available_stock FROM products WHERE product_id='P015'").fetchone()[0], 42)
        # T10：成功率 17/20 = 85%，发出超卖 0 单 < 目标 2 单
        ok = cur.execute("SELECT COUNT(*) FROM sync_log WHERE result LIKE '成功%'").fetchone()[0]
        check("T10 同步成功单数", ok, 17)
        # T10b（已修复，原来是假测试）：真查 issued 标记。
        # 只有 result='超卖' 且 issued=1 的才算已发出；拦截的超卖 issued=0，不算。
        # 原来的写法查 message LIKE '%已发出%'，而超卖的 message 写的是
        # “已拦截不发出”，里面没有“已发出”连在一起，不管代码怎样都通过。
        issued = cur.execute(
            "SELECT COUNT(*) FROM sync_log WHERE result='超卖' AND issued=1").fetchone()[0]
        check("T10b 发出超卖单数", issued, 0)

        con.close()
        print(f"\n共 {passed + failed} 个测试，通过 {passed}，失败 {failed}")
        sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
