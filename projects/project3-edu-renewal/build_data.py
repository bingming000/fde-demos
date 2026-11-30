"""建库：把 data/ 里的示例 CSV 写进 SQLite 库 project3.db。

表：
- students：学员（15 人）
- consultations：企业微信咨询（12 条）
- renewal_tasks：续费任务（建库时先清空，由 renewal.py 生成）

用法：python build_data.py
"""
import csv
import sqlite3
from pathlib import Path

BASE = Path(__file__).parent
DB_PATH = BASE / "project3.db"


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
            [(r["student_id"], r["name"], r["course"], r["expiry_date"],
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
