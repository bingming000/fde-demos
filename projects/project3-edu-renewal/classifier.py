"""模拟版 AI 咨询分类器（不用 Key 就能跑）。

作用：把一条企业微信咨询文字拆成意图，再给一句回答。
以后有 Key 了，把 classify() 换成调 LLM（见 prompt.md），
输出格式不变，其他代码（建库、续费、看板）不用改。

注意：这是规则模拟版，不是真大模型。真 LLM 只有 prompt.md
一个提示词模板，还没接过一次。
回答里没有“置信度”分数——规则版算不出分数，
所以只写“匹配方式：规则命中”，不要编一个“高/低”出来。

意图只有 5 种：price（问价）/ start（问开课）/ trial（问试听）
/ transfer（转人工）/ other（其他）。

规则顺序（顺序就是优先级，先命中先算）：
1. 转人工先判：退费、投诉、转人工、人工、退款。
2. 问价：多少钱、收费、价格、学费。
3. 问试听：试听。
4. 问开课：开课、开班、什么时候、几点上课。
5. 都对不上：其他，转人工。

注意：C010“课程多少钱，能试听吗？”同时提到问价和试听，
规则先命中问价，会判成 price；但真想问的是试听，
所以这一条模拟版会判错——这就是 12 条里错的那 1 条，
准确率 11/12 = 91.7% → 92%（示例）。
"""
import sqlite3
from datetime import date

COURSE_PRICE = {
    "数学": "4800 元/学期",
    "英语": "5200 元/学期",
    "编程": "6800 元/学期",
    "物理": "4600 元/学期",
    "语文": "4200 元/学期",
}

# 注意：回答本身不带“示例回答：”前缀，
# 要加前缀只在看板显示时加一次，别在这里和显示处各加一遍。
ANSWERS = {
    "price": "数学 4800 元/学期，英语 5200 元/学期，编程 6800 元/学期，"
             "物理 4600 元/学期，语文 4200 元/学期。具体以课程顾问为准。",
    "start": "下期班下周六上午 9 点开课，具体班级时间请看课表，或转人工确认。",
    "trial": "可以免费试听 1 节课，试听后不满意不用交钱。想约哪天？",
    "transfer": "好的，已帮您转人工客服，客服会在工作时间联系您。",
    "other": "这个问题我不太确定，已帮您转人工客服，请稍等。",
}


def _intent(text: str) -> str:
    if any(k in text for k in ["退费", "投诉", "转人工", "人工", "退款"]):
        return "transfer"
    if any(k in text for k in ["多少钱", "收费", "价格", "学费"]):
        return "price"
    if "试听" in text:
        return "trial"
    if any(k in text for k in ["开课", "开班", "什么时候", "几点上课"]):
        return "start"
    return "other"


def _course(text: str) -> str:
    for course in COURSE_PRICE:
        if course in text:
            return course
    return ""


def classify(text: str) -> dict:
    """输入一条咨询文字，输出意图 + 回答。真 LLM 版保持同样的输出格式。"""
    intent = _intent(text)
    course = _course(text)
    answer = ANSWERS[intent]
    # 问价又点了名课程，就把那门课的价格放在最前面
    if intent == "price" and course:
        answer = f"{course}课 {COURSE_PRICE[course]}。" + answer
    return {
        "intent": intent,
        "course": course or "未知",
        "answer": answer,
        "match": "规则命中",
        "needs_human": intent in ("transfer", "other"),
    }


def log_consultation(db_path, text: str, result: dict,
                     sender: str = "家长（看板提问）", msg_date: str = None) -> str:
    """把一次看板提问真的写回 consultations 表（本地 SQLite 模拟 CRM）。

    写的是分类结果：文字、意图、日期。intent_true 直接记这次判出来的意图，
    所以它不影响准确率的计算（新写的这条算答对）。
    返回新行的 msg_id（U001、U002……），写失败了会报异常，调用的人自己抓。
    """
    if msg_date is None:
        msg_date = date.today().isoformat()
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        used = [r[0] for r in cur.execute(
            "SELECT msg_id FROM consultations WHERE msg_id LIKE 'U%'").fetchall()]
        nums = [int(m[1:]) for m in used if m[1:].isdigit()]
        msg_id = "U%03d" % ((max(nums) + 1) if nums else 1)
        cur.execute(
            "INSERT INTO consultations VALUES (?,?,?,?,?,?)",
            (msg_id, text, sender, msg_date, result["intent"], None))
        conn.commit()
        return msg_id
    finally:
        conn.close()
