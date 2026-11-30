"""扫到期日，自动生成续费任务。

基准日就是今天（date.today()），不是写死的日子：
- days_left = 到期日 - 今天的天数。
- days_left <= 7 就生成任务：7 天内到期 3 人 + 已过期 2 人 = 5 条。
- 缺电话的学员，任务照样生成，但状态是“需补电话”，不能发企业微信。
- 反复跑不会重复：每次先清空 renewal_tasks 再生成。
- 到期日写错了（比如 2026-13-40）也不让整个任务崩掉：
  那条学员记成“日期格式错”，跳过，其他人照常生成，
  错的都存在 DATE_ERRORS 里，跑完会打印出来。

用法：python renewal.py
"""
import sqlite3
from datetime import date
from pathlib import Path

BASE = Path(__file__).parent
DB_PATH = BASE / "project3.db"
TODAY = date.today()

# 本次跑出来的日期格式错的学员：(student_id, name, expiry_date)
DATE_ERRORS = []


def _message(name, course, expiry, days_left):
    head = "[示例]" + name + "家长您好，" + course + "课"
    if days_left < 0:
        tail = "已于 " + expiry + " 到期（已过期 " + str(-days_left) + " 天），续费可继续原班上课，回复“续费”即可办理。"
        return head + tail
    if days_left == 0:
        tail = "今天 " + expiry + " 到期，续费可继续原班上课，回复“续费”即可办理。"
        return head + tail
    tail = "将于 " + expiry + " 到期（还剩 " + str(days_left) + " 天），续费可继续原班上课，回复“续费”即可办理。"
    return head + tail


def _parse_expiry(expiry):
    """把 'YYYY-MM-DD' 转成 date，格式错了就报 ValueError，调用的人自己抓。"""
    y, m, d = (int(x) for x in str(expiry).split("-"))
    return date(y, m, d)


def run_renewal():
    DATE_ERRORS.clear()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM renewal_tasks")
    tasks = []
    rows = cur.execute("SELECT student_id, name, course, expiry_date, phone FROM students").fetchall()
    for sid, name, course, expiry, phone in rows:
        try:
            days_left = (_parse_expiry(expiry) - TODAY).days
        except (ValueError, AttributeError, TypeError):
            # 日期写错了：记下来，跳过这个人，其他人照常生成，整个任务不崩
            DATE_ERRORS.append((sid, name, expiry))
            print(f"日期格式错，已跳过：{sid} {name}，到期日写的是 {expiry}")
            continue
        if days_left <= 7:
            status = "需补电话" if not phone else "待发送"
            tasks.append((sid, name, course, expiry, days_left, status,
                          _message(name, course, expiry, days_left),
                          TODAY.isoformat()))
    tasks = [(("T%03d" % (j + 1)),) + t for j, t in enumerate(tasks)]
    cur.executemany("INSERT INTO renewal_tasks VALUES (?,?,?,?,?,?,?,?,?)", tasks)
    conn.commit()
    conn.close()
    return tasks


if __name__ == "__main__":
    tasks = run_renewal()
    for t in tasks:
        print(t[0], t[2], t[3], t[4], "还剩", t[5], "天，", t[6])
    print("续费任务：", len(tasks), "条")
    if DATE_ERRORS:
        print("日期格式错的学员：", DATE_ERRORS)
