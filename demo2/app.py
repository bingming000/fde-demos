"""
Demo 2：AI 售后报修助手看板
运行：pip install -r requirements.txt
     streamlit run app.py
     浏览器打开 http://localhost:8501

现在用的是模拟版分类器（classifier.py，关键词规则，不用 Key）。
有 Key 后把 classifier.classify() 换成调 LLM（见 prompt.md），
看板、建库、评估都不用改。

看板分三块：
1. 试一试：粘贴一条新报修文字，现场看 AI 怎么拆
2. 工单列表：按紧急程度 / 设备 / 状态筛选，紧急的排前面
3. 评估：模拟版在 20 条标准答案上的准确率
"""
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from classifier import classify

DB_PATH = Path(__file__).parent / "demo2.db"

st.set_page_config(page_title="AI 售后报修助手 · Demo 2", layout="wide")
st.title("AI 售后报修助手 · Demo 2")
st.caption("客户微信发文字 → AI 拆成设备 / 故障 / 位置 / 紧急程度 → 生成工单 → 建议派单。拿不准的进复核，不自动派单。")


def load_orders() -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as con:
        return pd.read_sql_query("SELECT * FROM work_orders ORDER BY workorder_id", con)


# ---------- 1. 试一试 ----------
st.subheader("试一试：粘贴一条报修文字")
example = "二楼那台空调又不制冷了，嗡嗡响"
text = st.text_area("报修文字", value=example, height=80)
if st.button("AI 分类"):
    result = classify(text)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("设备", result["device"])
    c2.metric("故障", result["fault"])
    c3.metric("紧急程度", result["urgency"])
    c4.metric("置信度", result["confidence"])
    st.write(f"位置：{result['location']}　|　建议派单：{result['dispatch']}")
    if result["needs_review"]:
        st.warning("这条需要人工复核，不自动派单。")
    else:
        st.success("置信度够高，可以直接生成工单派单。")

# ---------- 2. 工单列表 ----------
st.subheader("工单列表（20 条）")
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
    # 紧急的排前面，再按工单号排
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
