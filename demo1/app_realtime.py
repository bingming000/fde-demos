"""
Demo 1 实时版看板：demo1/app_realtime.py
和 demo1/app.py 的区别（原 app.py 不动，已部署的链接不受影响）：
1. 后端可切换：没配 DATABASE_URL 时读本地 demo1.db（SQLite）；
   配了 DATABASE_URL 时读 Postgres（backend/db.py 的 POSTGRES_SCHEMA 建的表/视图，
   SQL 里的 ? 会在 Postgres 分支自动转成 %s）。
2. 实时刷新：每 30 秒自动重新读库（st_autorefresh，可在侧边栏关掉）。
   新单通过 API / 下面“微信群新订单入口”进来后，30 秒内 KPI 就会变。
3. 日期默认改成“最近 30 天”，不然今天的新单不在默认筛选里，KPI 看着没变。
4. 多了一个“微信群新订单入口”：在群里收到的下单消息，粘贴进来点“入库”，
   走和 API 一样的解析 + validate.py 校验 + 去重，不合格的进隔离、不入库。

运行：streamlit run app_realtime.py
部署到 Streamlit Cloud：主文件填 demo1/app_realtime.py，Secrets 里填 DATABASE_URL。
"""
import os
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE.parent / "backend"))
sys.path.insert(0, str(BASE))

DB_PATH = BASE / "demo1.db"
QUARANTINE_PATH = BASE / "data_clean" / "orders_quarantine.csv"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
# Streamlit Cloud 的 Secrets 不会自动变成环境变量，要从 st.secrets 里读。
if not DATABASE_URL:
    try:
        DATABASE_URL = str(st.secrets.get("DATABASE_URL", "")).strip()
    except Exception:
        pass

try:
    from ingest_wechat import ingest_order_text
except Exception:  # 本地没装 backend 依赖时，入口先隐藏，不影响看板
    ingest_order_text = None

st.set_page_config(page_title="销售订单数据看板 · Demo 1 实时版", layout="wide")
st.title("销售订单数据看板 · Demo 1（实时版）")
st.caption(
    "口径：只算已完成，去重，金额 = 数量 × 单价。"
    f"后端：{'Postgres（DATABASE_URL）' if DATABASE_URL else 'SQLite（demo1.db，未配 DATABASE_URL 时回落）'}。"
    "新单进来后 30 秒内自动刷新。"
)


def _pg_params(sql: str, params: list):
    """把 ? 占位符换成 :p0、:p1……，再把 list 参数换成 dict。
    SQLAlchemy 2 不接受 list 参数（会报 List argument must consist
    only of dictionaries），必须用 dict。这是 Demo 1 报错的原因，
    Demo 2 没传参数，所以没报错。"""
    pg_sql = sql
    d = {}
    for i, v in enumerate(params or []):
        pg_sql = pg_sql.replace("?", f":p{i}", 1)
        d[f"p{i}"] = v
    return pg_sql, d


def _pg_query(sql: str, params: list):
    """Postgres 分支：用 SQLAlchemy + psycopg，返回 DataFrame。"""
    from sqlalchemy import create_engine, text
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    pg_sql, d = _pg_params(sql, params)
    with engine.connect() as con:
        rows = con.execute(text(pg_sql), d).fetchall()
        cols = list(rows[0]._mapping.keys()) if rows else []
        return pd.DataFrame([dict(r._mapping) for r in rows], columns=cols)


def _pg_scalar(sql: str, params: list | None = None):
    from sqlalchemy import create_engine, text
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    pg_sql, d = _pg_params(sql, params or [])
    with engine.connect() as con:
        return con.execute(text(pg_sql), d).fetchone()


def read_df(sql: str, params: list) -> pd.DataFrame:
    if DATABASE_URL:
        return _pg_query(sql, params)
    with sqlite3.connect(DB_PATH) as con:
        return pd.read_sql_query(sql, con, params=params)


def get_conn():
    return sqlite3.connect(DB_PATH)


# ---------- 自动刷新（30 秒，可关） ----------
st.sidebar.header("实时")
auto_refresh = st.sidebar.checkbox("每 30 秒自动刷新", value=True)
if auto_refresh:
    try:
        from streamlit_autorefresh import st_autorefresh
        st_autorefresh(interval=30_000, key="rt-refresh")
    except Exception:
        st.sidebar.info("自动刷新组件未安装（pip install streamlit-autorefresh），"
                        "点下面的“刷新”按钮手动刷新。")
        if st.sidebar.button("刷新"):
            st.cache_data.clear()
            st.rerun()

# ---------- 微信群新订单入口 ----------
st.subheader("微信群新订单入口（实时同步的入口）")
st.caption("群里收到的下单消息粘贴进来，点“入库”。走和 API 一样的解析 + 校验，不合格的进隔离、不入库。")
order_text = st.text_input(
    "下单消息", value="下单：罗丹 电视 2台 4299 微信 已完成",
    help="格式：下单：客户名 产品 数量 单价 付款方式 状态")
if st.button("入库"):
    if ingest_order_text is None:
        st.error("ingest 模块不可用，请先在 backend 目录下跑 API。")
    else:
        result = ingest_order_text(order_text, sender="streamlit")
        if result["ok"]:
            st.success(f"已入库：{result['order_id']}，金额 {result['total_amount']:,} 元，30 秒内 KPI 会更新。")
            st.cache_data.clear()
        else:
            st.error(f"未入库（进隔离）：{'; '.join(result['errors'])}")

# ---------- 侧边栏：筛选（默认最近 30 天） ----------
st.sidebar.header("筛选")
today = date.today()
default_start = today - timedelta(days=30)
start_date = st.sidebar.date_input("开始日期", value=default_start)
end_date = st.sidebar.date_input("结束日期", value=today)
# 其余逻辑和 demo1/app.py 完全一致：只算 v_valid_orders，缺失进“未知”桶
# 为节省篇幅，这里复用原 app.py 的查询函数（复制过来，改成 read_df）


@st.cache_data(ttl=10)
def load_valid_orders(start: str, end: str, customer: str) -> pd.DataFrame:
    sql = """
    SELECT order_id, customer_id, order_date, product, quantity,
           unit_price, total_amount, status, payment_method,
           data_quality_flags
    FROM v_valid_orders
    WHERE (order_date BETWEEN ? AND ? OR order_date IS NULL)
    """
    params: list = [start, end]
    if customer != "全部":
        if customer == "未知客户":
            sql += " AND customer_id IS NULL"
        else:
            sql += " AND customer_id = ?"
            params.append(customer)
    sql += " ORDER BY order_date, order_id"
    return read_df(sql, params)


@st.cache_data(ttl=10)
def load_customers() -> list[str]:
    df = read_df("SELECT DISTINCT customer_id FROM v_valid_orders ORDER BY customer_id", [])
    ids = df["customer_id"].tolist() if not df.empty else []
    return ["全部"] + [i for i in ids if i] + (["未知客户"] if any(pd.isna(i) for i in ids) else [])


customer = st.sidebar.selectbox("客户", load_customers())
df = load_valid_orders(str(start_date), str(end_date), customer)

if DATABASE_URL:
    n, total = _pg_scalar(
        "SELECT COUNT(*), COALESCE(SUM(total_amount), 0) FROM v_valid_orders WHERE order_date IS NULL")
else:
    with get_conn() as con:
        n, total = con.execute(
            "SELECT COUNT(*), COALESCE(SUM(total_amount), 0) "
            "FROM v_valid_orders WHERE order_date IS NULL").fetchone()
unknown_n, unknown_total = int(n), int(total)

total_revenue = int(df["total_amount"].sum()) if not df.empty else 0
order_count = len(df)
avg_order = total_revenue // order_count if order_count else 0
distinct_customers = df["customer_id"].nunique(dropna=False)

c1, c2, c3, c4 = st.columns(4)
c1.metric("有效收入（所选条件内）", f"{total_revenue:,} 元")
c2.metric("有效订单数", f"{order_count} 单")
c3.metric("平均客单价", f"{avg_order:,} 元")
c4.metric("涉及客户数（含未知）", f"{distinct_customers} 个")
st.caption(f"标准答案（不过滤）：57 单，316,991 元。未知日期的有效订单另有 {unknown_n} 单，共 {unknown_total:,} 元，已计入上面 KPI，但不进趋势图。")

left, right = st.columns(2)
with left:
    st.subheader("每日有效收入趋势")
    if not df.empty:
        daily = df.groupby("order_date", as_index=False)["total_amount"].sum()
        daily = daily.rename(columns={"order_date": "日期", "total_amount": "有效收入"})
        st.line_chart(daily.set_index("日期"))
with right:
    st.subheader("Top 客户（按有效收入）")
    if not df.empty:
        top = (
            df.assign(客户=df["customer_id"].fillna("未知客户"))
            .groupby("客户", as_index=False)
            .agg(订单数=("order_id", "count"), 有效收入=("total_amount", "sum"))
            .sort_values("有效收入", ascending=False)
            .head(10)
        )
        st.bar_chart(top.set_index("客户")["有效收入"])
        st.dataframe(top, use_container_width=True, hide_index=True)

st.subheader("有效订单明细")
st.dataframe(df, use_container_width=True, hide_index=True)
