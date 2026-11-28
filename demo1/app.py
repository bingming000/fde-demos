"""
Demo 1：销售订单数据看板
运行：pip install -r requirements.txt
     streamlit run app.py
     浏览器打开 http://localhost:8501

口径（已定，见 validation-rules.md）：
- 有效订单 = 状态“已完成”才算，is_valid_order = 1
- 重复只算 1 次，金额 = 数量 × 单价重算（库里 total_amount 是生成列）
- 缺失不编造：缺客户归“未知客户”，缺日期归“未知日期”，缺付款归“未知”

看板怎么读：
- KPI 是“所选筛选条件内”的有效订单；日期筛选只对有日期的单生效，
  未知日期的单会单独提示，不会悄悄消失。
- 全部数据（不过滤）的标准答案：57 单，316,991 元。
"""
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).parent / "demo1.db"
QUARANTINE_PATH = Path(__file__).parent / "data_clean" / "orders_quarantine.csv"

st.set_page_config(page_title="销售订单数据看板 · Demo 1", layout="wide")
st.title("销售订单数据看板 · Demo 1")
st.caption("小贸易公司：老板每天早上想知道到底赚了多少钱。口径：只算已完成，去重，金额 = 数量 × 单价。")


def get_conn():
    """每次查询开一个新连接，读完就关，简单可靠。"""
    return sqlite3.connect(DB_PATH)


def load_valid_orders(start: str, end: str, customer: str) -> pd.DataFrame:
    """SQL 算有效订单明细：WHERE 先过滤，再 GROUP / 排序都交给 SQL 做。"""
    sql = """
    SELECT order_id, customer_id, order_date, product, quantity,
           unit_price, total_amount, status, payment_method,
           data_quality_flags
    FROM v_valid_orders
    WHERE (order_date BETWEEN ? AND ? OR order_date IS NULL)
    """
    # 注意：未知日期的单也算进 KPI 和 Top 客户，因为不知道它是哪天，
    # 删掉它就是少算收入。趋势图里它自然会被去掉（按日期分组时空值不参与），
    # 下面会单独提示有多少未知日期的单。
    params: list = [start, end]
    if customer != "全部":
        if customer == "未知客户":
            sql += " AND customer_id IS NULL"
        else:
            sql += " AND customer_id = ?"
            params.append(customer)
    sql += " ORDER BY order_date, order_id"
    with get_conn() as con:
        return pd.read_sql_query(sql, con, params=params)


def load_unknown_date_valid() -> tuple[int, int]:
    """未知日期的有效订单：有日期筛选时会被排除，所以单独算、单独提示。"""
    with get_conn() as con:
        n, total = con.execute(
            "SELECT COUNT(*), COALESCE(SUM(total_amount), 0) "
            "FROM v_valid_orders WHERE order_date IS NULL"
        ).fetchone()
    return n, total


@st.cache_data
def load_customers() -> list[str]:
    with get_conn() as con:
        ids = [r[0] for r in con.execute(
            "SELECT DISTINCT customer_id FROM v_valid_orders ORDER BY customer_id")]
    # None 在最后转成“未知客户”，放在列表里
    return ["全部"] + [i for i in ids if i] + (["未知客户"] if None in ids else [])


# ---------- 侧边栏：筛选 ----------
st.sidebar.header("筛选")
start_date = st.sidebar.date_input("开始日期", value=pd.to_datetime("2026-10-01").date())
end_date = st.sidebar.date_input("结束日期", value=pd.to_datetime("2026-11-25").date())
customer = st.sidebar.selectbox("客户", load_customers())
st.sidebar.info(
    "日期筛选只对有日期的单生效。\n\n"
    "未知日期的单不知道是哪天，删掉就是少算收入，"
    "所以它计入 KPI 和 Top 客户，但不进趋势图，下面会单独提示。"
)

df = load_valid_orders(str(start_date), str(end_date), customer)
unknown_n, unknown_total = load_unknown_date_valid()

# ---------- KPI ----------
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

# ---------- 趋势 + Top 客户 ----------
left, right = st.columns(2)
with left:
    st.subheader("每日有效收入趋势")
    if not df.empty:
        daily = df.groupby("order_date", as_index=False)["total_amount"].sum()
        daily = daily.rename(columns={"order_date": "日期", "total_amount": "有效收入"})
        st.line_chart(daily.set_index("日期"))
    else:
        st.info("所选条件下没有有效订单。")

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
    else:
        st.info("所选条件下没有有效订单。")

# ---------- 按产品 / 付款 / 地区 ----------
st.subheader("按产品、付款方式、地区拆分（只算有效订单）")
p1, p2, p3 = st.columns(3)
with p1:
    by_product = df.groupby("product", as_index=False)["total_amount"].sum().sort_values("total_amount", ascending=False)
    st.write("按产品")
    st.dataframe(by_product.rename(columns={"product": "产品", "total_amount": "有效收入"}), use_container_width=True, hide_index=True)
with p2:
    by_pay = df.assign(付款方式=df["payment_method"].fillna("未知")).groupby("付款方式", as_index=False)["total_amount"].sum().sort_values("total_amount", ascending=False)
    st.write("按付款方式")
    st.dataframe(by_pay, use_container_width=True, hide_index=True)
with p3:
    with get_conn() as con:
        by_region = pd.read_sql_query(
            """
            SELECT COALESCE(c.region, '未知地区') AS 地区,
                   COUNT(*) AS 订单数, SUM(o.total_amount) AS 有效收入
            FROM v_valid_orders o
            LEFT JOIN customers c ON o.customer_id = c.customer_id
            WHERE (o.order_date BETWEEN ? AND ? OR o.order_date IS NULL)
            GROUP BY c.region ORDER BY 有效收入 DESC
            """, con, params=[str(start_date), str(end_date)])
    st.write("按地区（JOIN 客户表）")
    st.dataframe(by_region, use_container_width=True, hide_index=True)

# ---------- 明细 + 异常 ----------
st.subheader("有效订单明细")
st.dataframe(df, use_container_width=True, hide_index=True)

st.subheader("异常订单：有数据质量旗标的单（要先看这里，再信总数）")
with get_conn() as con:
    abnormal = pd.read_sql_query(
        "SELECT order_id, customer_id, order_date, product, quantity, "
        "total_amount, status, payment_method, data_quality_flags "
        "FROM orders WHERE data_quality_flags IS NOT NULL "
        "ORDER BY order_id", con)
st.dataframe(abnormal, use_container_width=True, hide_index=True)
st.caption(f"clean 库里有旗标的单共 {len(abnormal)} 行。隔离区另有 5 行（3 重复 + 2 数量异常），不在库里。")
if QUARANTINE_PATH.exists():
    st.write("隔离区（orders_quarantine.csv）")
    st.dataframe(pd.read_csv(QUARANTINE_PATH), use_container_width=True, hide_index=True)

# ---------- 手算标准答案对照 ----------
st.subheader("手算标准答案对照（Day 7）")
check = pd.DataFrame([
    {"订单": "O1068", "手算": "3×1599=4797", "结论": "有效，归 C009"},
    {"订单": "O1033", "手算": "2×2299=4598，只算 1 次", "结论": "有效，归 C012"},
    {"订单": "O1069", "手算": "1×1599=1599，不是 1699", "结论": "有效，归未知客户"},
    {"订单": "O1040", "手算": "3×3599=10797", "结论": "有效，归未知日期"},
    {"订单": "O1086", "手算": "3×299=897", "结论": "有效，归未知客户/未知日期"},
])
st.dataframe(check, use_container_width=True, hide_index=True)
st.caption("5 条合计应为 22,688 元。如果看板算出来的 Top 客户里没有“未知客户”，或这 5 条对不上，说明口径错了。")
