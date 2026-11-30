"""项目 3 看板：教培机构 AI 咨询与续费提醒助手（示例数据）。

KPI：学员总数、7 天内到期、续费任务、AI 准确率（示例）。
下面有问答框和每条续费任务的“生成提醒”按钮。

注意：这次只改了前端样子（配色、卡片、间距），
业务逻辑、数字、数据、按钮名字全都没动。
"""
import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from classifier import classify, log_consultation
import renewal

BASE = Path(__file__).parent
DB_PATH = BASE / "project3.db"
TODAY = date.today()  # 基准日就是今天，不是写死的日子

st.set_page_config(
    page_title="项目 3 教培续费助手（示例）",
    page_icon="🎓",
    layout="wide",
)

# ---------- 前端样式：只管好看，不管算数 ----------
st.markdown("""
<style>
  .block-container { padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1100px; }
  /* 深青色大标题卡 */
  .hero {
    background: linear-gradient(135deg, #0f766e 0%, #115e59 55%, #134e4a 100%);
    color: #ffffff; border-radius: 18px; padding: 26px 28px 22px;
    box-shadow: 0 10px 28px rgba(15, 118, 110, 0.28); margin-bottom: 18px;
  }
  .hero h1 { color: #ffffff !important; font-size: 1.7rem; line-height: 1.3; margin: 0 0 6px; }
  .hero p { color: #ccfbf1; margin: 4px 0 0; font-size: 0.98rem; }
  .hero .tag {
    display: inline-block; background: rgba(255,255,255,0.16); color: #f0fdfa;
    border: 1px solid rgba(255,255,255,0.35); border-radius: 999px;
    padding: 3px 10px; font-size: 0.8rem; margin: 0 6px 6px 0;
  }
  /* KPI 卡片 */
  .kpi-card {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px;
    padding: 16px 18px 14px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
  }
  .kpi-card .label { color: #64748b; font-size: 0.85rem; margin-bottom: 4px; }
  .kpi-card .value { color: #0f172a; font-size: 1.9rem; font-weight: 800; line-height: 1.1; }
  .kpi-card .sub { color: #0f766e; font-size: 0.82rem; margin-top: 5px; font-weight: 600; }
  .kpi-card.warn { background: #fff7ed; border-color: #fed7aa; }
  .kpi-card.warn .sub { color: #c2410c; }
  /* 小节标题 */
  .section-title { font-size: 1.25rem; font-weight: 800; color: #0f172a; margin: 26px 0 4px; }
  .section-sub { color: #64748b; font-size: 0.9rem; margin-bottom: 12px; }
  /* AI 回答卡 */
  .answer-card {
    background: #f0fdfa; border: 1px solid #99f6e4; border-left: 5px solid #0f766e;
    border-radius: 12px; padding: 14px 16px; margin-top: 10px; color: #134e4a;
  }
  .chip {
    display: inline-block; background: #ccfbf1; color: #115e59; border-radius: 999px;
    padding: 3px 10px; font-size: 0.82rem; font-weight: 700; margin-right: 6px;
  }
  .chip.amber { background: #ffedd5; color: #9a3412; }
  /* 按钮：青色圆角 */
  div[data-testid="stButton"] > button {
    background: #0f766e; color: #ffffff; border: none; border-radius: 10px;
    padding: 0.45rem 1.1rem; font-weight: 700; box-shadow: 0 3px 10px rgba(15,118,110,0.25);
  }
  div[data-testid="stButton"] > button:hover { background: #0d9488; color: #ffffff; }
  div[data-testid="stTextInput"] input { border-radius: 10px; }
  div[data-testid="stTextArea"] textarea { border-radius: 10px; }
  /* 深色模式下 KPI 卡片也看得清 */
  @media (prefers-color-scheme: dark) {
    .kpi-card { background: #1e293b; border-color: #334155; }
    .kpi-card .value, .section-title { color: #f1f5f9; }
    .kpi-card .label, .section-sub { color: #94a3b8; }
    .kpi-card.warn { background: #431407; border-color: #9a3412; }
    .answer-card { background: #134e4a; border-color: #0f766e; color: #ccfbf1; }
  }
</style>
""", unsafe_allow_html=True)

# ---------- 大标题卡（深青色，和网页 Demo 一个风格） ----------
st.markdown(f"""
<div class="hero">
  <span class="tag">🎓 FDE 示例项目</span>
  <span class="tag">✦ CRM + 企业微信（本地模拟）</span>
  <span class="tag">✦ AI 咨询 · 自动续费提醒</span>
  <h1>教培机构 AI 咨询与续费提醒助手</h1>
  <p>全部数据都是示例，不是真实学员。基准日 {TODAY.isoformat()}（今天）。<br>
  分类是规则模拟版，不是真大模型；企业微信和 CRM 也是本地模拟，没有接真接口。<br>
  以前靠人记，每月漏十几人（示例）；自动扫描后漏 0 人（示例）。</p>
</div>
""", unsafe_allow_html=True)

if not DB_PATH.exists():
    st.error("还没建库，先跑：python build_data.py ，再跑 python renewal.py")
    st.stop()

conn = sqlite3.connect(DB_PATH)
students = pd.read_sql("SELECT * FROM students", conn)
consults = pd.read_sql("SELECT * FROM consultations", conn)
tasks = pd.read_sql("SELECT * FROM renewal_tasks ORDER BY task_id", conn)
conn.close()

# 准确率：12 条里答对几条（示例）——逻辑和原来一模一样
# 只算 CSV 里那 12 条原始咨询，看板提问新写回的行（U 开头）不算进去，
# 这样准确率不会因为你多问了几句就变。
correct = sum(1 for _, row in consults.iterrows()
              if not str(row["msg_id"]).startswith("U")
              and classify(row["text"])["intent"] == row["intent_true"])
total_consults = sum(1 for _, row in consults.iterrows()
                     if not str(row["msg_id"]).startswith("U"))
accuracy = round(correct / total_consults * 100) if total_consults else 0

# 到期人数是现场算的（到期日 − 今天），不是手写的数字
def _days_left(expiry):
    try:
        y, m, d = (int(x) for x in str(expiry).split("-"))
        return (date(y, m, d) - TODAY).days
    except (ValueError, AttributeError, TypeError):
        return None

_days = [_days_left(e) for e in students["expiry_date"]]
expiring_7 = sum(1 for d in _days if d is not None and 0 <= d <= 7)
expired_n = sum(1 for d in _days if d is not None and d < 0)

# ---------- KPI 卡片：4 列，每列一张圆角白卡 ----------
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f"""<div class="kpi-card"><div class="label">👥 学员总数</div>
    <div class="value">{len(students)} 人</div><div class="sub">CRM 里 {len(students)} 名学员</div></div>""",
                unsafe_allow_html=True)
with k2:
    st.markdown(f"""<div class="kpi-card warn"><div class="label">⏰ 7 天内到期</div>
    <div class="value">{expiring_7} 人</div><div class="sub">快到期了，别漏了</div></div>""",
                unsafe_allow_html=True)
with k3:
    st.markdown(f"""<div class="kpi-card"><div class="label">📋 续费任务</div>
    <div class="value">{len(tasks)} 条</div><div class="sub">已过期 {expired_n} 人也在里面</div></div>""",
                unsafe_allow_html=True)
with k4:
    st.markdown(f"""<div class="kpi-card"><div class="label">🤖 AI 准确率（示例）</div>
    <div class="value">{accuracy}%</div><div class="sub">答对 {correct} / {total_consults} 条</div></div>""",
                unsafe_allow_html=True)

# ---------- 一键扫描：按钮和原来一样 ----------
st.markdown('<div class="section-sub" style="margin-top:16px;">点下面这个按钮，会重新扫一遍到期日，再生成续费任务。</div>',
            unsafe_allow_html=True)
if st.button("一键扫描到期（重新生成续费任务）"):
    new_tasks = renewal.run_renewal()
    st.session_state["scan_msg"] = (
        f"已重新扫描（基准日 {TODAY.isoformat()}）：共 {len(new_tasks)} 条续费任务，"
        f"其中需补电话 {sum(1 for t in new_tasks if t[6] == '需补电话')} 条。"
    )
    st.rerun()
if "scan_msg" in st.session_state:
    st.success(st.session_state["scan_msg"])

# ---------- 1. 问一问 AI ----------
st.markdown('<div class="section-title">💬 1. 问一问 AI（模拟版）</div>'
            '<div class="section-sub">在企业微信里问一句，AI 先猜你问的是什么，再回答。'
            '分类是规则模拟版，不是真大模型；每次提问都会真的写回 consultations 表（本地模拟 CRM）。</div>',
            unsafe_allow_html=True)
q = st.text_input("在企业微信里问一句，比如：课程多少钱？", value="课程多少钱？")
if st.button("提问"):
    res = classify(q)
    try:
        saved_id = log_consultation(DB_PATH, q, res)
        saved_note = f"已写回 consultations 表（{saved_id}）。"
    except Exception as exc:  # 写回失败也不挡着回答，只告诉你一声
        saved_note = f"写回失败，没存上：{exc}"
    st.session_state["last_qa"] = {"q": q, "res": res, "note": saved_note}
    st.rerun()
if "last_qa" in st.session_state:
    _qa = st.session_state["last_qa"]
    _res = _qa["res"]
    _human = "是" if _res["needs_human"] else "否"
    st.markdown(f"""<div class="answer-card">
    <span class="chip">意图：{_res["intent"]}</span>
    <span class="chip">匹配方式：{_res["match"]}</span>
    <span class="chip amber">要转人工：{_human}</span>
    <p style="margin:10px 0 0;">示例回答：{_res["answer"]}</p>
    <p style="margin:6px 0 0; font-size: 0.82rem; color: #64748b;">{_qa["note"]}</p></div>""",
                unsafe_allow_html=True)

# ---------- 2. 续费任务 ----------
st.markdown('<div class="section-title">📋 2. 续费任务</div>'
            '<div class="section-sub">点“生成提醒”，就会写好一条能直接发到企业微信的话。</div>',
            unsafe_allow_html=True)
st.dataframe(tasks, use_container_width=True)
for _, row in tasks.iterrows():
    days = int(row["days_left"])
    badge = "🔴 已过期" if days < 0 else ("🟠 快到期" if days <= 3 else "🟡 7 天内到期")
    with st.container(border=True):
        left, right = st.columns([3, 1])
        with left:
            st.markdown(f"**{row['name']}** · {row['course']}课 · {row['expiry_date']} 到期 · {badge}（还剩 {days} 天）")
            st.caption(f"状态：{row['status']} ｜ 任务号 {row['task_id']}")
        with right:
            if st.button("生成提醒",
                         key=f"btn_{row['task_id']}"):
                st.session_state[f"msg_{row['task_id']}"] = row["message"]
    if f"msg_{row['task_id']}" in st.session_state:
        st.text_area("企业微信提醒话术（可复制）",
                     st.session_state[f"msg_{row['task_id']}"],
                     key=f"txt_{row['task_id']}")

# ---------- 3 & 4. 两张表，和原来一样 ----------
st.markdown('<div class="section-title">👥 3. 学员表（示例）</div>', unsafe_allow_html=True)
st.dataframe(students, use_container_width=True)

st.markdown('<div class="section-title">💬 4. 企业微信咨询记录（示例）</div>'
            '<div class="section-sub">上面问答框里每问一次，就会多一行（U 开头的就是新问的）。</div>',
            unsafe_allow_html=True)
st.dataframe(consults, use_container_width=True)
