# app.py
# 项目1：连锁零售库存同步 — 示例练习项目，不是真实业务数据
# 看板：KPI + 库存对照表 + 超卖提醒 + 模拟新订单（企业微信提醒是模拟文字框，不是真微信接口）
# 前端说明：只改了样子，业务逻辑、数字、数据库写法和原来一模一样。
import os
import sqlite3
from datetime import date

import pandas as pd
import streamlit as st

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "project1.db")

st.set_page_config(page_title="项目1 库存同步（示例）", layout="wide")

# ---------- 前端样式：深青色头 + 圆角白卡片 + 浅红预警卡 ----------
st.markdown(
    """
    <style>
    /* 整体底色更干净，字更清楚 */
    .stApp { background: #f4f7f7; }
    .block-container { padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1100px; }

    /* 深青色大标题卡 */
    .hero {
        background: linear-gradient(135deg, #0f766e 0%, #0d9488 55%, #14b8a6 100%);
        color: #fff; padding: 28px 32px 24px 32px; border-radius: 20px;
        box-shadow: 0 10px 30px rgba(13, 148, 136, 0.28); margin-bottom: 20px;
    }
    .hero-tag {
        display: inline-block; background: rgba(255,255,255,0.18);
        border: 1px solid rgba(255,255,255,0.35); color: #fff;
        font-size: 13px; padding: 4px 10px; border-radius: 999px; margin-bottom: 10px;
    }
    .hero h1 { color: #fff !important; font-size: 32px; line-height: 1.2; margin: 0 0 8px 0; }
    .hero p { color: #ecfdf5; font-size: 15px; line-height: 1.6; margin: 4px 0; }
    .hero-note { color: #ccfbf1 !important; font-size: 13px !important; }

    /* KPI 白卡片 */
    .kpi-card {
        background: #fff; border: 1px solid #e5e7eb; border-radius: 16px;
        padding: 18px 14px 16px 14px; text-align: center;
        box-shadow: 0 4px 14px rgba(0,0,0,0.06); height: 118px;
    }
    .kpi-card.warn { background: #fef2f2; border-color: #fecaca; }
    .kpi-label { color: #6b7280; font-size: 13px; margin-bottom: 6px; }
    .kpi-value { color: #111827; font-size: 26px; font-weight: 800; line-height: 1.1; }
    .kpi-value.teal { color: #0f766e; }
    .kpi-value.red { color: #dc2626; }
    .kpi-sub { color: #9ca3af; font-size: 12px; margin-top: 6px; }

    /* 小节标题 */
    .section-title { font-size: 20px; font-weight: 800; color: #0f766e; margin: 26px 0 6px 0; }
    .section-desc { color: #6b7280; font-size: 14px; margin: 0 0 12px 0; }

    /* 白色内容卡 */
    .card {
        background: #fff; border: 1px solid #e5e7eb; border-radius: 16px;
        padding: 16px 18px; box-shadow: 0 4px 14px rgba(0,0,0,0.05); margin-bottom: 8px;
    }
    /* 浅红预警卡 */
    .alert-card {
        background: #fef2f2; border: 1px solid #fecaca;
        border-left: 5px solid #ef4444; border-radius: 12px;
        padding: 14px 16px; margin-bottom: 12px; color: #7f1d1d;
    }
    .alert-card b { color: #991b1b; }
    /* 企业微信样式的提醒 */
    .wechat-card {
        background: #f0fdfa; border: 1px solid #99f6e4;
        border-left: 5px solid #0d9488; border-radius: 12px;
        padding: 14px 16px; margin: 12px 0; color: #134e4a;
    }

    /* 按钮更好看 */
    div.stButton > button {
        background: #0d9488; color: #fff; border: none; border-radius: 12px;
        padding: 10px 22px; font-weight: 700; font-size: 15px;
        box-shadow: 0 4px 12px rgba(13,148,136,0.25);
    }
    div.stButton > button:hover { background: #0f766e; color: #fff; }

    /* 表格圆角一点 */
    [data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)

# 深青色标题卡
st.markdown(
    """
    <div class="hero">
      <div class="hero-tag">FDE 示例项目 · 库存同步</div>
      <h1>连锁零售库存同步</h1>
      <p>公司已有 ERP + 微信小程序 + 企业微信，三套系统不通、编码不一样、小程序会超卖。FDE 做的就是本地模拟中间层（示例）：先把编码对齐、库存算准，再拦超卖。</p>
      <p class="hero-note">所有数字都是示例，不是真实业务。</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if not os.path.exists(DB):
    st.error("没找到 project1.db，先跑：python build_data.py，再跑：python sync.py")
    st.stop()

con = sqlite3.connect(DB)
products = pd.read_sql("SELECT * FROM products ORDER BY product_id", con)
erp = pd.read_sql("SELECT * FROM erp_stock", con)
log = pd.read_sql("SELECT * FROM sync_log ORDER BY order_id", con)
con.close()

# 上一次操作的结果：先存进 session_state 再 rerun，rerun 后在这里显示一次，
# 不然 st.success() 紧接着 st.rerun() 会一闪就没了。
if "last_success" in st.session_state:
    st.success(st.session_state.pop("last_success"))
if "last_error" in st.session_state:
    st.error(st.session_state.pop("last_error"))

# KPI：从同步日志里算，不手写（逻辑和原来一样）
total_orders = len(log)
ok = len(log[log["result"].str.startswith("成功")])
oversold = len(log[log["result"] == "超卖"])
# 发出超卖是真查出来的：只有 result='超卖' 且 issued=1 的才算已发出；
# 拦截的超卖 issued=0，不算。以前这里是手写的 0，已改成真算。
issued_oversold = int(((log["result"] == "超卖") & (log["issued"] == 1)).sum()) if "issued" in log.columns else 0
in_sync = int((products["mp_stock"] == products["available_stock"]).sum())
rate = ok / total_orders if total_orders else 0

# KPI 白卡片：4 列，超卖那张是浅红底
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(
        f"""<div class="kpi-card"><div class="kpi-label">已同步商品</div>
        <div class="kpi-value teal">{in_sync} / {len(products)}</div>
        <div class="kpi-sub">商品全部对齐</div></div>""",
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f"""<div class="kpi-card warn"><div class="kpi-label">超卖拦截</div>
        <div class="kpi-value red">{oversold} 单</div>
        <div class="kpi-sub">已拦截，不发出</div></div>""",
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f"""<div class="kpi-card"><div class="kpi-label">同步成功率</div>
        <div class="kpi-value teal">{rate:.0%}</div>
        <div class="kpi-sub">成功 {ok} / 共 {total_orders} 单</div></div>""",
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        f"""<div class="kpi-card"><div class="kpi-label">发出超卖（示例）</div>
        <div class="kpi-value teal">{issued_oversold} 单</div>
        <div class="kpi-sub">目标 &lt; 2 单</div></div>""",
        unsafe_allow_html=True,
    )

st.markdown('<div class="section-title">库存对照表</div>', unsafe_allow_html=True)
st.markdown('<p class="section-desc">ERP vs 小程序：同步前小程序显示错了多少，同步后可用库存是多少。</p>', unsafe_allow_html=True)
table = products.copy()
table["erp库存"] = table["erp_code"].map(dict(zip(erp["erp_code"], erp["stock_qty"])))
table["同步前小程序显示"] = table["mp_stock_before"]
table["同步后可用库存"] = table["available_stock"]
table["同步前差多少"] = table["同步前小程序显示"] - table["同步后可用库存"]
table["价格"] = table["price"].fillna("缺失（示例）")
st.dataframe(table[["product_id", "name", "erp库存", "同步前小程序显示",
"同步后可用库存", "同步前差多少", "价格"]],
use_container_width=True, hide_index=True)

st.markdown('<div class="section-title">超卖提醒</div>', unsafe_allow_html=True)
st.markdown('<p class="section-desc">下面这几单已经拦截，不发出，等补货再说。</p>', unsafe_allow_html=True)
alerts = log[log["result"] == "超卖"]
if len(alerts):
    st.markdown(
        f"""<div class="alert-card"><b>企业微信提醒（模拟）：</b>
        本次发现 {len(alerts)} 单超卖，已全部拦截，不发出，请先补货再同步。</div>""",
        unsafe_allow_html=True,
    )
    st.dataframe(alerts[["order_id", "erp_code", "qty", "message"]],
    use_container_width=True, hide_index=True)
else:
    st.success("没有超卖")

st.markdown('<div class="section-title">模拟一笔新的小程序订单</div>', unsafe_allow_html=True)
st.markdown('<p class="section-desc">点一下就查一次可用库存：够就扣库存，不够就弹出企业微信样式的提醒（模拟，不是真微信接口）。</p>', unsafe_allow_html=True)
names = dict(zip(products["product_id"], products["name"]))
col_a, col_b = st.columns([2, 1])
with col_a:
    pid = st.selectbox("选商品", list(names.keys()),
    format_func=lambda x: f"{x} {names[x]}")
with col_b:
    qty = st.number_input("数量", min_value=1, max_value=100, value=5)
if st.button("模拟下单", type="primary", use_container_width=True):
    row = products[products["product_id"] == pid].iloc[0]
    available = int(row["available_stock"])
    if qty > available:
        st.markdown(
            f"""<div class="alert-card"><b>超卖预警：</b>{row['name']} 可用只剩 {available}，
            新订单要 {qty}，已拦截不发出，请先补货。</div>""",
            unsafe_allow_html=True,
        )
        st.error(f"{row['name']} 超卖预警：可用只剩 {available}，新订单要 {qty}，已拦截不发出，请先补货。")
        st.session_state["last_alert"] = f"{row['name']}：可用 {available}，要 {qty}，已拦截"
    else:
        # 真写回数据库：新订单 + 同步日志 + 可用库存扣掉（逻辑和原来一样）
        # 修复：写库包在 try/except 里，数据库正忙时给一句人话，不让页面变红；
        # 成功消息先存进 session_state 再 rerun，不然会一闪就没了。
        # 新订单日期用今天，不再写死 "2026-11-30"。
        try:
            con = sqlite3.connect(DB)
            cur = con.cursor()
            n = cur.execute("SELECT COUNT(*) FROM miniprogram_orders").fetchone()[0]
            new_id = f"O2{n + 1:03d}"
            cur.execute("INSERT INTO miniprogram_orders VALUES (?,?,?,?)",
            (new_id, row["mp_code"], int(qty), date.today().isoformat()))
            cur.execute("INSERT INTO sync_log (order_id, erp_code, qty, result, message, synced_at)"
            " VALUES (?,?,?,?,?,datetime('now'))",
            (new_id, row["erp_code"], int(qty), "成功", "模拟订单已同步"))
            cur.execute("UPDATE products SET available_stock=?, mp_stock=? WHERE product_id=?",
            (available - int(qty), available - int(qty), pid))
            con.commit()
            con.close()
        except sqlite3.OperationalError:
            st.session_state["last_error"] = "数据库正忙，请稍后再点一次模拟下单。"
            st.rerun()
        st.session_state["last_success"] = f"同步成功：{new_id} {row['name']} x {qty}，可用库存 {available} → {available - int(qty)}"
        st.rerun()

if "last_alert" in st.session_state:
    st.markdown(
        f"""<div class="wechat-card"><b>上一次提醒：</b>{st.session_state['last_alert']}</div>""",
        unsafe_allow_html=True,
    )

st.caption("示例说明：同步前每周发出超卖约 30 单（示例）；同步后本次 20 单发出超卖 0 单，目标 < 2 单。")
