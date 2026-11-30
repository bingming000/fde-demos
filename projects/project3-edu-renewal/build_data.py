"""建库：把 data/ 里的示例 CSV 写进 SQLite 库 project3.db。

表：
- students：学员（15 人）
- consultations：企业微信咨询（12 条）
- renewal_tasks：续费任务（建库时先清空，由 renewal.py 生成）

到期日不是写死的日子，而是按“今天 + 相对天数”生成，
这样不管哪天跑，S001 永远是 +2 天、S003 永远是 +7 天，
测试和手算答案在任何日期都成立。
CSV 里那一列到期日只留作参考，建库时以相对天数那张表为准。

用法：python build_data.py
"""
import csv
import sqlite3
from datetime import date, timedelta
from pathlib import Path

BASE = Path(__file__).parent
DB_PATH = BASE / "project3.db"

# 到期日相对今天的天数（以 2026-11-30 那版数据为基准算出来的偏移）
EXPIRY_OFFSETS = {
    "S001": 2, "S002": 5, "S003": 7, "S004": -2, "S005": -10,
    "S006": 20, "S007": 46, "S008": 25, "S009": 63, "S010": 100,
    "S011": 12, "S012": 36, "S013": 30, "S014": 82, "S015": 15,
}


def _expiry_date(student_id: str, csv_date: str) -> str:
    """到期日 = 今天 + 相对天数；没有偏移的学员才用 CSV 里的日子。"""
    offset = EXPIRY_OFFSETS.get(student_id)
    if offset is None:
        return csv_date
    return (date.today() + timedelta(days=offset)).isoformat()


def build_db() -> dict:
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE students (
        student_id TEXT PRIMARY KEY, name TEXT, course TEXT,
        expiry_date TEXT, crm_status TEXT, phone TEXT)""")
    cur.execute("""CREATE TABLE consultations (
        msg_id TEXT PRIMARY KEY, text TEXT, sender TEXT,
        msg_date TEXT, intent_true TEXT, student_id TEXT)""")
    cur.execute("""CREATE TABLE renewal_tasks (
        task_id TEXT PRIMARY KEY, student_id TEXT, name TEXT, course TEXT,
        expiry_date TEXT, days_left INTEGER, status TEXT,
        message TEXT, created_date TEXT)""")

    with open(BASE / "data" / "students.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        cur.executemany(
            "INSERT INTO students VALUES (?,?,?,?,?,?)",
            [(r["student_id"], r["name"], r["course"],
              _expiry_date(r["student_id"], r["expiry_date"]),
              r["crm_status"], r["phone"] or None) for r in rows])

    with open(BASE / "data" / "consultations.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        cur.executemany(
            "INSERT INTO consultations VALUES (?,?,?,?,?,?)",
            [(r["msg_id"], r["text"], r["sender"], r["msg_date"],
              r["intent_true"], r["student_id"]) for r in rows])

    conn.commit()
    counts = {
        "students": cur.execute("SELECT COUNT(*) FROM students").fetchone()[0],
        "consultations": cur.execute("SELECT COUNT(*) FROM consultations").fetchone()[0],
    }
    conn.close()
    return counts


if __name__ == "__main__":
    print(build_db())
    print("建库完成：", DB_PATH)
