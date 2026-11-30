"""Project 2 示例：仓库出入库与配送调度看板（Streamlit）。

示例项目，不是真实公司。数据全在 project2.db 里。
跑法：streamlit run app.py
"""
import os
import sqlite3

import pandas as pd
import streamlit as st

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "project2.db")

st.set_page_config(page_title="仓库调度看板（示例）", layout="wide")
st.title("仓库出入库与配送调度看板")
st.caption("示例项目：公司已有 WMS + PDA 扫码、ERP、配送系统，问题是三套系统没接通，调度靠手动复制。数据全部是示例，不是真实公司。")

# 新来的示例订单轮着用，避免每次点按钮都造同一单
NEW_ORDERS = [
    dict(order_id="O2013", customer="示例超市M", product="矿泉水24瓶装", category="饮料",
         qty=5, unit_price=12, route="A线-市区", address="市区中山路13号", stock_available=20),
    dict(order_id="O2014", customer="示例便利店N", product="方便面整箱", category="食品",
         qty=6, unit_price=25, route="B线-城东", address="城东解放路14号", stock_available=30),
    dict(order_id="O2015", customer="示例日用店O", product="洗衣液", category="日用品",
         qty=4, unit_price=18, route="C线-城西", address="城西建设路15号", stock_available=25),
]


def load(table):
    conn = sqlite3.connect(DB)
    try:
        return pd.read_sql_query(f"SELECT * FROM {table}", conn)
    finally:
        conn.close()


if not os.path.exists(DB):
    st.error("找不到 project2.db，先跑：python build_data.py")
    st.stop()

# 让同步逻辑可被看板调用
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sync import advance_delivery, kpi, sync_erp_order  # noqa: E402

orders = load("outbound_orders")
deliveries = load("deliveries")
drivers = load("drivers")
logs = load("dispatch_log").sort_values("log_id", ascending=False).head(10)
k = kpi(DB)

# KPI
c1, c2, c3, c4 = st.columns(4)
c1.metric("出库（待配送）", f"{k['pending']} 笔")
c2.metric("配送中", f"{k['in_transit']} 笔")
c3.metric("已签收", f"{k['signed']} 笔")
c4.metric("自动派单率", f"{k['auto_rate_pct']}%（{k['deliveries']}/{k['total_orders']}）")
st.info("示例口径：手工派一单 40 分钟 → 自动 5 分钟；每天手动复制 2 小时 → 自动同步 0 分钟。")

# 按钮
b1, b2 = st.columns(2)
with b1:
    if st.button("ERP 新来一笔出库单"):
        existing = set(orders["order_id"])
        nxt = next((o for o in NEW_ORDERS if o["order_id"] not in existing), None)
        if nxt is None:
            st.warning("示例新单 O2013–O2015 都已入库，想再试就重新跑 python build_data.py。")
        else:
            r = sync_erp_order(DB, nxt)
            if r["ok"]:
                st.success(f"已自动派单：{nxt['order_id']} → 配送单 {r['delivery_id']}")
            else:
                st.warning(f"{nxt['order_id']} 没派成：{r['reason']}")
        st.rerun()
with b2:
    if st.button("推进到下一步"):
        r = advance_delivery(DB)
        if r["ok"]:
            st.success(f"{r['delivery_id']}：{r['from']} → {r['to']}")
        else:
            st.info("没有未签收的配送单了。")
        st.rerun()

# 配送看板：出库 -> 配送中 -> 签收
st.subheader("配送看板：出库 → 配送中 → 签收")
board = deliveries.merge(
    orders[["order_id", "customer", "product", "qty"]], on="order_id", how="left"
).merge(drivers[["driver_id", "name"]], on="driver_id", how="left")
board = board[["delivery_id", "order_id", "customer", "product", "qty", "name", "route", "status"]]
board.columns = ["配送单", "出库单", "客户", "商品", "数量", "司机", "路线", "状态"]
st.dataframe(board, use_container_width=True)

# 库存柱状图（按品类）
st.subheader("库存（按品类，示例）")
stock = orders.groupby("category")["stock_available"].sum().reset_index()
stock.columns = ["品类", "库存件数"]
st.bar_chart(stock.set_index("品类"))

# 异常单 + 日志
st.subheader("要人工处理的单（示例）")
blocked = orders[orders["status"].isin(["待补地址", "缺货待补"])]
st.dataframe(
    blocked[["order_id", "customer", "product", "qty", "stock_available", "status"]],
    use_container_width=True,
)
st.subheader("最近调度日志")
st.dataframe(logs[["created_at", "order_id", "action", "detail"]], use_container_width=True)
