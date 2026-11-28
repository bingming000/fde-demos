"""
跑分类器，生成工单库 demo2.db
运行：python3 build_workorders.py
产出：demo2.db（work_orders 表，20 条）
      data_clean/workorders.csv
工单号：W001 起，按 request_id 顺序编。
工单状态：置信度低 -> 需复核，其他 -> 待派单。
"""
import csv
import sqlite3
from pathlib import Path

from classifier import classify

BASE = Path(__file__).parent
RAW = BASE / "data" / "repair_requests.csv"
OUT_DIR = BASE / "data_clean"
DB_PATH = BASE / "demo2.db"


def main():
    OUT_DIR.mkdir(exist_ok=True)
    with open(RAW, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    workorders = []
    for i, r in enumerate(rows, start=1):
        pred = classify(r["text"])
        workorders.append({
            **r,
            "workorder_id": f"W{i:03d}",
            "device_pred": pred["device"],
            "fault_pred": pred["fault"],
            "location_pred": pred["location"],
            "urgency_pred": pred["urgency"],
            "confidence": pred["confidence"],
            "dispatch": pred["dispatch"],
            "status": "需复核" if pred["needs_review"] else "待派单",
        })

    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    con.executescript("""
    CREATE TABLE work_orders (
      workorder_id TEXT PRIMARY KEY,
      request_id TEXT UNIQUE,
      text TEXT,
      reporter TEXT,
      report_date TEXT,
      device_true TEXT, fault_true TEXT, urgency_true TEXT, location_true TEXT,
      device_pred TEXT, fault_pred TEXT, urgency_pred TEXT, location_pred TEXT,
      confidence TEXT,
      dispatch TEXT,
      status TEXT
    );
    """)
    for w in workorders:
        con.execute(
            "INSERT INTO work_orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (w["workorder_id"], w["request_id"], w["text"], w["reporter"], w["report_date"],
             w["device_true"], w["fault_true"], w["urgency_true"], w["location_true"],
             w["device_pred"], w["fault_pred"], w["urgency_pred"], w["location_pred"],
             w["confidence"], w["dispatch"], w["status"]))
    con.commit()

    fields = ["workorder_id", "request_id", "text", "reporter", "report_date",
              "device_true", "fault_true", "urgency_true", "location_true",
              "device_pred", "fault_pred", "urgency_pred", "location_pred",
              "confidence", "dispatch", "status"]
    with open(OUT_DIR / "workorders.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for w in workorders:
            writer.writerow({k: w[k] for k in fields})

    print(f"工单：{len(workorders)} 条")
    print(f"需复核：{sum(1 for w in workorders if w['status'] == '需复核')} 条")
    print(f"紧急（预测）：{sum(1 for w in workorders if w['urgency_pred'] == '紧急')} 条")
    con.close()


if __name__ == "__main__":
    main()
