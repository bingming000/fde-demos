"""Project 2 示例：仓库出入库与配送调度看板（Streamlit）。

示例项目，不是真实公司。数据全在 project2.db 里。
跑法：streamlit run app.py

前端只改样子：深青色头图 + 圆角 KPI 卡 + 状态小标签。
业务逻辑、数字、数据都没动。
"""
import os
import sqlite3
import sys

import pandas as pd
import streamlit as st

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "project2.db")

st.set_page_config(page_title="仓库调度看板（示例）", page_icon="🚚", layout="wide")

# ---------- 样子：只改 CSS，不改逻辑 ----------
st.markdown(
    """
<style>
  /* 藏掉默认菜单和页脚，页面更干净 */
  #MainMenu {visibility: hidden;}
  footer {visibility: hidden;}
  .block-container {padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1100px;}

  /* 深青色头图 */
  .hero {
    background: linear-gradient(135deg, #0f766e 0%, #0d9488 55%, #14b8a6 100%);
    border-radius: 18px; padding: 26px 30px 22px; color: #fff;
    box-shadow: 0 12px 30px rgba(13, 148, 136, .28); margin-bottom: 18px;
  }
  .hero .badge {
    display: inline-block; background: rgba(255,255,255,.18);
    border: 1px solid rgba(255,255,255,.35); color: #fff;
    font-size: 12px; font-weight: 700; letter-spacing: .06em;
    padding: 4px 10px; border-radius: 999px; margin-bottom: 10px;
  }
  .hero h1 {color: #fff !important; font-size: 30px; line-height: 1.25; margin: 0 0 6px;}
  .hero p {color: #e6fffa !important; font-size: 15px; line-height: 1.6; margin: 0;}
  .hero .chips {margin-top: 12px;}
  .hero .chip {
    display: inline-block; background: rgba(255,255,255,.16);
    border: 1px solid rgba(255,255,255,.28); color: #fff;
    font-size: 12px; padding: 4px 10px; border-radius: 999px; margin-right: 6px;
  }

  /* KPI 卡 */
  .kpi-card {
    background: #fff; border: 1px solid #e5e7eb; border-radius: 14px;
    padding: 16px 18px; box-shadow: 0 4px 14px rgba(0,0,0,.06);
  }
  .kpi-card .label {color: #6b7280; font-size: 13px; font-weight: 600;}
  .kpi-card .value {color: #111827; font-size: 30px; font-weight: 800; line-height: 1.2; margin: 4px 0 2px;}
  .kpi-card .sub {color: #9ca3af; font-size: 12px;}
  .kpi-card.teal {border-top: 4px solid #0d9488;}
  .kpi-card.amber {border-top: 4px solid #f59e0b;}
  .kpi-card.blue {border-top: 4px solid #3b82f6;}
  .kpi-card.green {border-top: 4px solid #22c55e;}

  /* 小提示条 */
  .callout {
    background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 12px;
    padding: 12px 16px; color: #065f46; font-size: 14px; margin: 14px 0 18px;
  }

  /* 段落标题 */
  .section-title {
    color: #111827; font-size: 19px; font-weight: 800;
    border-left: 5px solid #0d9488; padding-left: 10px; margin: 26px 0 12px;
  }
  .section-note {color: #6b7280; font-size: 13px; margin: -6px 0 12px;}

  /* 按钮：圆角、深青色 */
  .stButton > button {
    background: #0d9488 !important; color: #fff !important;
    border: 1px solid #0d9488 !important; border-radius: 999px !important;
    padding: 10px 18px !important; font-weight: 700 !important;
    box-shadow: 0 4px 12px rgba(13, 148, 136, .25) !important;
  }
  .stButton > button:hover {background: #0f766e !important; border-color: #0f766e !important;}

  /* 状态小标签 */
  .pill {
    display: inline-block; padding: 3px 10px; border-radius: 999px;
    font-size: 12px; font-weight: 700; white-space: nowrap;
  }
  .pill-out {background: #fef3c7; color: #92400e;}
  .pill-transit {background: #dbeafe; color: #1e40af;}
  .pill-signed {background: #dcfce7; color: #166534;}
  .pill-warn {background: #fee2e2; color: #991b1b;}

  /* 配送表外壳：手机上横向滚动，8 列不会被切掉 */
  .board-wrap {overflow-x: auto; border-radius: 14px;}
  .board {width: 100%; border-collapse: separate; border-spacing: 0; font-size: 14px;
    background: #fff; border: 1px solid #e5e7eb; border-radius: 14px; overflow: hidden;}
  .board th {background: #f0fdfa; color: #0f766e; text-align: left; padding: 10px 12px; font-size: 13px;}
  .board td {padding: 10px 12px; border-top: 1px solid #f3f4f6; color: #1f2937;}
  .board tr:hover td {background: #f9fafb;}

  .footer-note {color: #9ca3af; font-size: 12px; text-align: center; margin-top: 28px;}
</style>
""",
    unsafe_allow_html=True,
)

# 新来的示例订单轮着用，避免每次点按钮都造同一单
NEW_ORDERS = [
    dict(order_id="O2013", customer="示例超市M", product="矿泉水24瓶装", category="饮料",
         qty=5, unit_price=12, route="A线-市区", address="市区中山路13号", stock_available=20),
    dict(order_id="O2014", customer="示例便利店N", product="方便面整箱", category="食品",
         qty=6, unit_price=25, route="B线-城东", address="城东解放路14号", stock_available=30),
    dict(order_id="O2015", customer="示例日用店O", product="洗衣液", category="日用品",
         qty=4, unit_price=18, route="C线-城西", address="城西建设路15号", stock_available=25),
]


ALLOWED_TABLES = {"outbound_orders", "deliveries", "drivers", "dispatch_log", "stock"}


def load(table):
    """只允许读白名单里的表，表名不直接拼进 SQL。"""
    if table not in ALLOWED_TABLES:
        raise ValueError(f"不允许读这张表：{table}")
    conn = sqlite3.connect(DB)
    try:
        return pd.read_sql_query(f"SELECT * FROM {table}", conn)
    finally:
        conn.close()


def pill(status):
    """状态 -> 彩色小标签（只改样子，不改状态值）。"""
    cls = {"出库": "pill-out", "配送中": "pill-transit", "已签收": "pill-signed"}.get(status, "pill-warn")
    return f'<span class="pill {cls}">{status}</span>'


if not os.path.exists(DB):
    st.error("找不到 project2.db，先跑：python build_data.py")
    st.stop()

# 让同步逻辑可被看板调用
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sync import advance_delivery, kpi, sync_erp_order  # noqa: E402

orders = load("outbound_orders")
deliveries = load("deliveries")
drivers = load("drivers")
logs = load("dispatch_log").sort_values("log_id", ascending=False).head(10)
k = kpi(DB)

# ---------- 头图 ----------
st.markdown(
    """
<div class="hero">
  <span class="badge">FDE · 示例项目</span>
  <h1>仓库出入库与配送调度看板</h1>
  <p>公司已有 WMS + PDA 扫码、ERP、配送系统，问题是三套系统没接通，调度靠手动复制。这层就是把它们接通：ERP 来单 → 自动校验 → 自动派单。</p>
  <div class="chips"><span class="chip">WMS + PDA</span><span class="chip">ERP 订单</span><span class="chip">配送系统</span><span class="chip">数据全部是示例</span></div>
</div>
""",
    unsafe_allow_html=True,
)

# ---------- KPI 卡（数字和原来一模一样） ----------
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        f'<div class="kpi-card amber"><div class="label">出库（待配送）</div>'
        f'<div class="value">{k["pending"]} 笔</div><div class="sub">等司机来取货</div></div>',
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f'<div class="kpi-card blue"><div class="label">配送中</div>'
        f'<div class="value">{k["in_transit"]} 笔</div><div class="sub">正在路上</div></div>',
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        f'<div class="kpi-card green"><div class="label">已签收</div>'
        f'<div class="value">{k["signed"]} 笔</div><div class="sub">客户已收到</div></div>',
        unsafe_allow_html=True,
    )
with c4:
    st.markdown(
        f'<div class="kpi-card teal"><div class="label">自动派单率</div>'
        f'<div class="value">{k["auto_rate_pct"]}%</div>'
        f'<div class="sub">{k["deliveries"]} / {k["total_orders"]} 笔已自动派单</div></div>',
        unsafe_allow_html=True,
    )

st.markdown(
    '<div class="callout">示例口径：手工派一单 40 分钟 → 自动 5 分钟；每天手动复制 2 小时 → 自动同步 0 分钟。</div>',
    unsafe_allow_html=True,
)

# 上一次点按钮的结果：先存到 session_state，rerun 后再显示（不然 success 一闪就没了）
if "notice" in st.session_state:
    _kind, _text = st.session_state.pop("notice")
    {"success": st.success, "warning": st.warning, "error": st.error, "info": st.info}[_kind](_text)

# ---------- 按钮（逻辑和原来一模一样） ----------
b1, b2 = st.columns(2)
with b1:
    if st.button("ERP 新来一笔出库单", use_container_width=True):
        existing = set(orders["order_id"])
        nxt = next((o for o in NEW_ORDERS if o["order_id"] not in existing), None)
        if nxt is None:
            st.session_state["notice"] = ("warning", "示例新单 O2013–O2015 都已入库，想再试就重新跑 python build_data.py。")
        else:
            try:
                r = sync_erp_order(DB, nxt)
            except sqlite3.OperationalError:
                st.session_state["notice"] = ("error", "数据库正忙（可能有人同时在点），请等几秒再点一次。")
                st.rerun()
            if r["ok"]:
                st.session_state["notice"] = ("success", f"已自动派单：{nxt['order_id']} → 配送单 {r['delivery_id']}")
            else:
                st.session_state["notice"] = ("warning", f"{nxt['order_id']} 没派成：{r['reason']}")
        st.rerun()
with b2:
    if st.button("推进到下一步", use_container_width=True):
        try:
            r = advance_delivery(DB)
        except sqlite3.OperationalError:
            st.session_state["notice"] = ("error", "数据库正忙（可能有人同时在点），请等几秒再点一次。")
            st.rerun()
        if r["ok"]:
            st.session_state["notice"] = ("success", f"{r['delivery_id']}：{r['from']} → {r['to']}")
        else:
            st.session_state["notice"] = ("info", "没有未签收的配送单了。")
        st.rerun()

# ---------- 配送看板：出库 -> 配送中 -> 签收 ----------
st.markdown('<div class="section-title">配送看板</div><div class="section-note">出库 → 配送中 → 签收，点“推进到下一步”就会往前走一格。</div>', unsafe_allow_html=True)
board = deliveries.merge(
    orders[["order_id", "customer", "product", "qty"]], on="order_id", how="left"
).merge(drivers[["driver_id", "name"]], on="driver_id", how="left")
board = board[["delivery_id", "order_id", "customer", "product", "qty", "name", "route", "status"]]

rows = "".join(
    "<tr>"
    f"<td>{r.delivery_id}</td><td>{r.order_id}</td><td>{r.customer}</td>"
    f"<td>{r.product}</td><td>{r.qty}</td><td>{r.name}</td>"
    f"<td>{r.route}</td><td>{pill(r.status)}</td>"
    "</tr>"
    for r in board.itertuples(index=False)
)
st.markdown(
    "<div class='board-wrap'><table class='board'><tr><th>配送单</th><th>出库单</th><th>客户</th><th>商品</th>"
    "<th>数量</th><th>司机</th><th>路线</th><th>状态</th></tr>"
    f"{rows}</table></div>",
    unsafe_allow_html=True,
)

# ---------- 当前库存柱状图：从 stock 表按品类算（已扣掉已出库的数量） ----------
# 注意：不能拿订单表的 stock_available 求和——那是每笔订单的库存快照，
# 同一个商品出现多次就会被数好几遍。
st.markdown('<div class="section-title">当前库存（按品类，示例）</div>', unsafe_allow_html=True)
stock_df = load("stock")
stock = stock_df.groupby("category")["current_stock"].sum().reset_index()
stock.columns = ["品类", "当前库存件数"]
st.bar_chart(stock.set_index("品类"))
st.caption(
    f"当前库存合计 {int(stock_df['current_stock'].sum())} 件"
    f"（初始 {int(stock_df['initial_stock'].sum())} 件，已扣掉已出库的数量）。"
)

# ---------- 异常单 + 日志 ----------
st.markdown('<div class="section-title">要人工处理的单（示例）</div>', unsafe_allow_html=True)
blocked = orders[orders["status"].isin(["待补地址", "缺货待补"])]
if blocked.empty:
    st.success("没有要人工处理的单。")
else:
    st.dataframe(
        blocked[["order_id", "customer", "product", "qty", "stock_available", "status"]],
        use_container_width=True,
    )
st.markdown('<div class="section-title">最近调度日志</div>', unsafe_allow_html=True)
st.dataframe(logs[["created_at", "order_id", "action", "detail"]], use_container_width=True)

st.markdown('<div class="footer-note">示例项目 · 数据全部是示例，不是真实公司</div>', unsafe_allow_html=True)
