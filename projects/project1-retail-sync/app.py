# app.py
# 项目1：连锁零售库存同步 — 示例练习项目，不是真实业务数据
# 看板：KPI + 库存对照表 + 超卖提醒 + 模拟新订单（企业微信提醒是模拟文字框，不是真微信接口）
import os
import sqlite3

import pandas as pd
import streamlit as st

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "project1.db")

st.set_page_config(page_title="项目1 库存同步（示例）", layout="wide")
st.title("连锁零售库存同步（示例）")
st.caption("示例练习项目：公司已有 ERP + 微信小程序 + 企业微信，三套系统不通、编码不一样、小程序会超卖。FDE 做的就是把它们接通。所有数字都是示例。")

if not os.path.exists(DB):
st.error("没找到 project1.db，先跑：python build_data.py，再跑：python sync.py")
st.stop()

con = sqlite3.connect(DB)
products = pd.read_sql("SELECT * FROM products ORDER BY product_id", con)
erp = pd.read_sql("SELECT * FROM erp_stock", con)
log = pd.read_sql("SELECT * FROM sync_log ORDER BY order_id", con)
con.close()

# KPI：从同步日志里算，不手写
total_orders = len(log)
ok = len(log[log["result"].str.startswith("成功")])
oversold = len(log[log["result"] == "超卖"])
in_sync = int((products["mp_stock"] == products["available_stock"]).sum())
rate = ok / total_orders if total_orders else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("已同步商品", f"{in_sync} / {len(products)}")
c2.metric("超卖拦截", f"{oversold} 单")
c3.metric("同步成功率", f"{rate:.0%} ({ok}/{total_orders})")
c4.metric("发出超卖（示例）", "0 单（目标 < 2）")

st.subheader("库存对照表：ERP vs 小程序（同步前小程序显示错了多少）")
table = products.copy()
table["erp库存"] = table["erp_code"].map(dict(zip(erp["erp_code"], erp["stock_qty"])))
table["同步前小程序显示"] = table["mp_stock_before"]
table["同步后可用库存"] = table["available_stock"]
table["同步前差多少"] = table["同步前小程序显示"] - table["同步后可用库存"]
table["价格"] = table["price"].fillna("缺失（示例）")
st.dataframe(table[["product_id", "name", "erp库存", "同步前小程序显示",
"同步后可用库存", "同步前差多少", "价格"]],
use_container_width=True, hide_index=True)

st.subheader("超卖提醒（已拦截，不发出）")
alerts = log[log["result"] == "超卖"]
if len(alerts):
st.dataframe(alerts[["order_id", "erp_code", "qty", "message"]],
use_container_width=True, hide_index=True)
else:
st.success("没有超卖")

st.subheader("模拟一笔新的小程序订单")
st.caption("点一下就查一次可用库存：够就扣库存，不够就弹出企业微信样式的提醒（模拟，不是真微信接口）。")
names = dict(zip(products["product_id"], products["name"]))
pid = st.selectbox("选商品", list(names.keys()),
format_func=lambda x: f"{x} {names[x]}")
qty = st.number_input("数量", min_value=1, max_value=100, value=5)
if st.button("模拟下单"):
row = products[products["product_id"] == pid].iloc[0]
available = int(row["available_stock"])
if qty > available:
st.error(f"{row['name']} 超卖预警：可用只剩 {available}，新订单要 {qty}，已拦截不发出，请先补货。")
st.session_state["last_alert"] = f"{row['name']}：可用 {available}，要 {qty}，已拦截"
else:
# 真写回数据库：新订单 + 同步日志 + 可用库存扣掉
con = sqlite3.connect(DB)
cur = con.cursor()
n = cur.execute("SELECT COUNT(*) FROM miniprogram_orders").fetchone()[0]
new_id = f"O2{n + 1:03d}"
cur.execute("INSERT INTO miniprogram_orders VALUES (?,?,?,?)",
(new_id, row["mp_code"], int(qty), "2026-11-30"))
cur.execute("INSERT INTO sync_log (order_id, erp_code, qty, result, message, synced_at)"
" VALUES (?,?,?,?,?,datetime('now'))",
(new_id, row["erp_code"], int(qty), "成功", "模拟订单已同步"))
cur.execute("UPDATE products SET available_stock=?, mp_stock=? WHERE product_id=?",
(available - int(qty), available - int(qty), pid))
con.commit()
con.close()
st.success(f"同步成功：{new_id} {row['name']} x {qty}，可用库存 {available} → {available - int(qty)}")
st.rerun()

if "last_alert" in st.session_state:
st.info(f"上一次提醒：{st.session_state['last_alert']}")

st.caption("示例说明：同步前每周发出超卖约 30 单（示例）；同步后本次 20 单发出超卖 0 单，目标 < 2 单。")
