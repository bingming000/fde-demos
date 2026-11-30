"""验收测试：12 个测试，全部通过才算做完。

跑之前会先跑 build_data.py 和 renewal.py 重建数据库，
所以直接跑这个文件就行。

用法：python test_acceptance.py
"""
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))

import build_data
import renewal
from classifier import classify

DB_PATH = BASE / "project3.db"
passed = []
failed = []


def check(name: str, cond: bool, detail: str = ""):
    (passed if cond else failed).append(name)
    print(("通过 " if cond else "失败 ") + name + (f"（{detail}）" if detail else ""))


def main() -> int:
    build_data.build_db()
    renewal.run_renewal()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    total = cur.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    check("T1 学员一共 15 人", total == 15, f"实际 {total} 人")

    exp7 = cur.execute(
        "SELECT COUNT(*) FROM students WHERE expiry_date BETWEEN '2026-11-30' AND '2026-12-07'"
    ).fetchone()[0]
    check("T2 7 天内到期 3 人", exp7 == 3, f"实际 {exp7} 人")

    expired = cur.execute(
        "SELECT COUNT(*) FROM students WHERE expiry_date < '2026-11-30'"
    ).fetchone()[0]
    check("T3 已过期 2 人", expired == 2, f"实际 {expired} 人")

    no_phone = cur.execute(
        "SELECT student_id FROM students WHERE phone IS NULL OR phone = ''"
    ).fetchall()
    check("T4 缺电话 1 人，是 S006", [r[0] for r in no_phone] == ["S006"],
          f"实际 {[r[0] for r in no_phone]}")

    tasks = cur.execute("SELECT COUNT(*) FROM renewal_tasks").fetchone()[0]
    check("T5 续费任务 5 条", tasks == 5, f"实际 {tasks} 条")

    task_ids = [r[0] for r in cur.execute(
        "SELECT student_id FROM renewal_tasks ORDER BY student_id").fetchall()]
    check("T6 任务就是 S001–S005", task_ids == ["S001", "S002", "S003", "S004", "S005"],
          f"实际 {task_ids}")

    no_phone_tasks = cur.execute(
        "SELECT COUNT(*) FROM renewal_tasks WHERE status = '需补电话'").fetchone()[0]
    check("T7 本次 5 条任务都有电话，需补电话 0 条", no_phone_tasks == 0,
          f"实际 {no_phone_tasks} 条")

    r = classify("课程多少钱？")
    check("T8 C001 判成问价 price", r["intent"] == "price", f"实际 {r['intent']}")
    check("T9 问价回答里有 4800", "4800" in r["answer"])

    r2 = classify("我要退费，帮我转人工")
    check("T10 退费判成转人工 transfer", r2["intent"] == "transfer"
          and r2["needs_human"] is True, f"实际 {r2['intent']}")

    rows = cur.execute("SELECT msg_id, text, intent_true FROM consultations").fetchall()
    correct = sum(1 for _, text, true in rows if classify(text)["intent"] == true)
    acc = round(correct / len(rows) * 100)
    check("T11 准确率 92%（示例）：12 条答对 11 条", correct == 11 and acc == 92,
          f"答对 {correct}/12，{acc}%")

    msg = cur.execute(
        "SELECT message FROM renewal_tasks WHERE student_id = 'S001'").fetchone()[0]
    check("T12 S001 提醒话术里有名字、课程和到期日",
          all(k in msg for k in ["小明", "数学", "2026-12-02"]), msg)

    conn.close()
    print(f"\n{len(passed)} 通过，{len(failed)} 失败")
    if failed:
        print("失败的测试：", failed)
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
