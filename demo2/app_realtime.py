"""
Demo 2 实时版看板：demo2/app_realtime.py
和 demo2/app.py 的区别（原 app.py 不动，已部署的链接不受影响）：
1. 后端可切换：没配 DATABASE_URL 时读本地 demo2.db（SQLite）；
   配了 DATABASE_URL 时读 Postgres（Supabase，backend/migrate.sql 建的表）。
2. 实时刷新：每 30 秒自动重新读库（st_autorefresh，可在侧边栏关掉）。
   新工单进来后，30 秒内 KPI 就会变。
3. 多了一个“报修入口”：粘贴一条报修文字，点“生成工单并入库”，
   走和 API 一样的分类 + 入库，不合格的（设备未知）进复核、不自动派单。

运行：streamlit run app_realtime.py
部署到 Streamlit Cloud：主文件填 demo2/app_realtime.py，Secrets 里填 DATABASE_URL。
"""
import os
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE.parent / "backend"))
sys.path.insert(0, str(BASE))

# 先在自己这里读 DATABASE_URL（和 Demo 1 实时版一模一样的做法），
# 不要只靠 import db 时顺带读到的那个值。
# 之前 Demo 2 的 bug 就在这里：import db 时读 Secrets 的时机不可靠，
# 读到的值可能是空的或旧的，导致后面连 Postgres 失败。
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL:
    try:
        DATABASE_URL = str(st.secrets.get("DATABASE_URL", "")).strip()
    except Exception:
        pass
# 把读到的值写回环境变量，让后面 import 的 db.py 也用同一个值。
if DATABASE_URL:
    os.environ["DATABASE_URL"] = DATABASE_URL

from classifier import classify  # noqa: E402

try:
    from db import insert_workorder, pg_workorder_count  # noqa: E402
    import db as _db
    # db.py 在 import 时自己读了一次 DATABASE_URL，如果和上面读到的不一样，
    # 以上面（直接从 st.secrets 读到的）为准。
    _db.DATABASE_URL = DATABASE_URL
except Exception:
    insert_workorder = None
    pg_workorder_count = None

# 兜底：如果上面两步都没读到，再试一次 st.secrets。
if not DATABASE_URL:
    try:
        DATABASE_URL = str(st.secrets.get("DATABASE_URL", "")).strip()
    except Exception:
        pass

DB_PATH = BASE / "demo2.db"
COLS = ("workorder_id, text, device_pred, fault_pred, location_pred,"
        " urgency_pred, confidence, dispatch, status")

st.set_page_config(page_title="AI 售后报修助手 · Demo 2（实时版）", layout="wide")
st.title("AI 售后报修助手 · Demo 2（实时版）")
st.caption(
    "客户微信发文字 → AI 拆成设备 / 故障 / 位置 / 紧急程度 → 生成工单 → 建议派单。"
    f"后端：{'Postgres（DATABASE_URL）' if DATABASE_URL else 'SQLite（demo2.db，未配 DATABASE_URL 时回落）'}。"
    "新工单进来后 30 秒内自动刷新。"
)


def _pg_query(sql: str):
    from sqlalchemy import create_engine, text
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    with engine.connect() as con:
        rows = con.execute(text(sql)).fetchall()
        return pd.DataFrame([dict(r._mapping) for r in rows])


def _safe_host() -> str:
    """只显示主机和端口，不显示密码，供报错时对照用。"""
    try:
        from urllib.parse import urlparse
        u = urlparse(DATABASE_URL)
        return f"{u.hostname}:{u.port or ''}"
    except Exception:
        return "（读不到地址）"


def load_orders() -> pd.DataFrame:
    sql = f"SELECT {COLS} FROM work_orders ORDER BY workorder_id"
    if DATABASE_URL:
        try:
            return _pg_query(sql)
        except Exception as e:
            # 连 Postgres 失败时不要整页崩掉：先回落到本地 SQLite，
            # 并在页面上写清楚是哪个主机连不上，方便对照 Demo 1。
            st.error(
                "Postgres 连不上，先用本地 SQLite 显示（20 条旧数据）。"
                f"要连的主机是 {_safe_host()}，和 Demo 1 实时版的 Secrets 里那一行"
                "的主机对一下是不是一样。报错原文："
                f"{type(e).__name__}: {str(e)[:300]}"
            )
    with sqlite3.connect(DB_PATH) as con:
        return pd.read_sql_query(sql, con)


def _next_ids() -> tuple[str, str]:
    if DATABASE_URL and pg_workorder_count is not None:
        n = pg_workorder_count()
    else:
        with sqlite3.connect(DB_PATH) as con:
            n = con.execute("SELECT COUNT(*) FROM work_orders").fetchone()[0]
    return f"W{n + 1:03d}", f"R{n + 1:03d}"


# ---------- 自动刷新（30 秒，可关） ----------
st.sidebar.header("实时")
auto_refresh = st.sidebar.checkbox("每 30 秒自动刷新", value=True)
if auto_refresh:
    try:
        from streamlit_autorefresh import st_autorefresh
        st_autorefresh(interval=30_000, key="rt-refresh-demo2")
    except Exception:
        st.sidebar.info("自动刷新组件未安装（pip install streamlit-autorefresh），"
                        "点下面的“刷新”按钮手动刷新。")
        if st.sidebar.button("刷新"):
            st.cache_data.clear()
            st.rerun()

# ---------- 1. 报修入口 ----------
st.subheader("报修入口（实时同步的入口）")
st.caption("群里收到的报修文字粘贴进来，点“生成工单并入库”。AI 先分类，拿不准的进复核、不自动派单。")
example = "二楼那台空调又不制冷了，嗡嗡响"
text = st.text_area("报修文字", value=example, height=80)
if st.button("生成工单并入库"):
    result = classify(text)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("设备", result["device"])
    c2.metric("故障", result["fault"])
    c3.metric("紧急程度", result["urgency"])
    c4.metric("置信度", result["confidence"])
    st.write(f"位置：{result['location']}　|　建议派单：{result['dispatch']}")
    if result["needs_review"]:
        st.warning("这条需要人工复核，不自动派单。")
    if insert_workorder is None:
        st.error("入库模块不可用，请先检查 backend/db.py。")
    else:
        wo_id, req_id = _next_ids()
        wo = {
            "workorder_id": wo_id,
            "request_id": req_id,
            "text": text,
            "device": result["device"],
            "fault": result["fault"],
            "location": result["location"],
            "urgency": result["urgency"],
            "confidence": result["confidence"],
            "dispatch": result["dispatch"],
            "status": "需复核" if result["needs_review"] else "待处理",
        }
        try:
            insert_workorder(wo)
            st.success(f"已入库：{wo_id}，30 秒内 KPI 会更新。")
            st.cache_data.clear()
        except Exception as e:
            st.error(f"入库失败：{e}")

# ---------- 2. 工单列表 ----------
st.subheader("工单列表")
df = load_orders()
if df.empty:
    st.info("库里还没有工单，先跑 python3 build_workorders.py。")
else:
    total = len(df)
    urgent = int((df["urgency_pred"] == "紧急").sum())
    review = int((df["status"] == "需复核").sum())
    k1, k2, k3 = st.columns(3)
    k1.metric("工单总数", f"{total} 条")
    k2.metric("紧急工单", f"{urgent} 条")
    k3.metric("需复核", f"{review} 条")

    col1, col2, col3 = st.columns(3)
    urgency_filter = col1.selectbox("紧急程度", ["全部", "紧急", "一般", "低"])
    device_filter = col2.selectbox("设备", ["全部"] + sorted(df["device_pred"].unique().tolist()))
    status_filter = col3.selectbox("状态", ["全部"] + sorted(df["status"].unique().tolist()))

    view = df.copy()
    if urgency_filter != "全部":
        view = view[view["urgency_pred"] == urgency_filter]
    if device_filter != "全部":
        view = view[view["device_pred"] == device_filter]
    if status_filter != "全部":
        view = view[view["status"] == status_filter]
    order = {"紧急": 0, "一般": 1, "低": 2}
    view = view.assign(_o=view["urgency_pred"].map(order)).sort_values(["_o", "workorder_id"]).drop(columns=["_o"])

    st.dataframe(
        view[["workorder_id", "text", "device_pred", "fault_pred", "location_pred",
              "urgency_pred", "confidence", "dispatch", "status"]].rename(columns={
                  "workorder_id": "工单", "text": "原文", "device_pred": "设备",
                  "fault_pred": "故障", "location_pred": "位置",
                  "urgency_pred": "紧急程度", "confidence": "置信度",
                  "dispatch": "建议派单", "status": "状态"}),
        use_container_width=True, hide_index=True)
    st.caption("注意：R010 设备是“未知”，所以是唯一一条需复核的单。紧急单宁可误判为紧急，也不要漏判。")

# ---------- 3. 评估 ----------
st.subheader("评估：模拟版分类器在 20 条标准答案上的表现")
st.write("设备 20/20（100%）　|　故障 20/20（100%）　|　紧急程度 19/20（95%）　|　位置 20/20（100%）　|　四项合计 79/80（98.8%）")
st.write("唯一失败：R012“四楼洗衣机洗到一半就停了，重启也没用”，标准紧急程度是“一般”，模拟版判成了“低”。原因：故障归了“其他”，紧急程度就默认给了“低”，没从“停了、重启也没用”读出“已经不能用了”。")
st.write("紧急漏判 0 条：标准紧急的 7 条全被判成了紧急。这一点比总分更重要。")
st.caption("提醒：这 20 条措辞比较干净，分数会偏高，不代表真实微信消息也这么高。换真 LLM 后，用同一份 20 条再跑一遍才能比出进步。")
