"""项目 3 看板：教培机构 AI 咨询与续费提醒助手（示例数据）。

KPI：学员总数、7 天内到期、续费任务、AI 准确率（示例）。
下面有问答框和每条续费任务的“生成提醒”按钮。
"""
import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from classifier import classify
import renewal

BASE = Path(__file__).parent
DB_PATH = BASE / "project3.db"
TODAY = date(2026, 11, 30)

st.set_page_config(page_title="项目 3 教培续费助手（示例）", layout="wide")
st.title("教培机构 AI 咨询与续费提醒助手（示例数据）")
st.caption("全部数据都是示例，不是真实学员。基准日 2026-11-30。"
           "以前靠人记，每月漏十几人（示例）；自动扫描后漏 0 人（示例）。")

if not DB_PATH.exists():
    st.error("还没建库，先跑：python build_data.py ，再跑 python renewal.py")
    st.stop()

conn = sqlite3.connect(DB_PATH)
students = pd.read_sql("SELECT * FROM students", conn)
consults = pd.read_sql("SELECT * FROM consultations", conn)
tasks = pd.read_sql("SELECT * FROM renewal_tasks ORDER BY task_id", conn)
conn.close()

# 准确率：12 条里答对几条（示例）
correct = sum(1 for _, row in consults.iterrows()
              if classify(row["text"])["intent"] == row["intent_true"])
accuracy = round(correct / len(consults) * 100) if len(consults) else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("学员总数", f"{len(students)} 人")
c2.metric("7 天内到期", "3 人")
c3.metric("续费任务", f"{len(tasks)} 条")
c4.metric("AI 准确率（示例）", f"{accuracy}%（{correct}/12）")

if st.button("一键扫描到期（重新生成续费任务）"):
    renewal.run_renewal()
    st.rerun()

st.subheader("1. 问一问 AI（模拟版）")
q = st.text_input("在企业微信里问一句，比如：课程多少钱？", value="课程多少钱？")
if st.button("提问"):
    res = classify(q)
    st.write("意图：", res["intent"], "｜置信度：", res["confidence"],
             "｜要转人工：" , "是" if res["needs_human"] else "否")
    st.success(res["answer"])

st.subheader("2. 续费任务")
st.dataframe(tasks, use_container_width=True)
for _, row in tasks.iterrows():
    if st.button(f"生成提醒：{row['name']}（{row['course']}，{row['expiry_date']} 到期）",
                 key=f"btn_{row['task_id']}"):
        st.session_state[f"msg_{row['task_id']}"] = row["message"]
    if f"msg_{row['task_id']}" in st.session_state:
        st.text_area("企业微信提醒话术（可复制）",
                     st.session_state[f"msg_{row['task_id']}"],
                     key=f"txt_{row['task_id']}")

st.subheader("3. 学员表（示例）")
st.dataframe(students, use_container_width=True)

st.subheader("4. 企业微信咨询记录（示例）")
st.dataframe(consults, use_container_width=True)
