"""
FastAPI 入口：微信群 → 后台数据库 → 看板 / OA

启动（本地 SQLite 回落模式，不用配 Postgres）：
    cd backend
    pip install -r requirements.txt
    uvicorn api:app --reload --port 8000

接口：
- POST /ingest/order   群里下单：{"text": "下单：罗丹 电视 2台 4299 微信 已完成"}
- POST /ingest/repair  群里报修：{"text": "二楼那台空调又不制冷了，嗡嗡响"}
- POST /classify        只分类不入库：{"text": "..."}
- GET  /workorders     工单列表（可按 urgency / device / status 筛）
- PATCH /workorders/{id}  改状态：{"status": "已派单"} / {"status": "已完成"}
- GET  /health          健康检查 + 当前后端是 postgres 还是 sqlite

鉴权：写接口都要带请求头 X-Ingest-Secret，值是环境变量 INGEST_SECRET，
本地默认是 demo-secret（只能练手，上生产必须改）。读接口 /health、/workorders
暂时不鉴权，因为看板要读；正式用时给看板一个只读密钥，另行再加。
"""
import os
import sqlite3
import sys
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException

BASE = Path(__file__).parent.parent
sys.path.insert(0, str(BASE / "demo2"))
sys.path.insert(0, str(Path(__file__).parent))

from classifier import classify  # noqa: E402
from db import (DATABASE_URL, DEMO2_SQLITE, backend_name, insert_workorder,  # noqa: E402
                pg_workorder_count)
from ingest_wechat import ingest_order_text  # noqa: E402

app = FastAPI(title="FDE Demos API：微信群 → 后台数据库")
INGEST_SECRET = os.getenv("INGEST_SECRET", "demo-secret")


def _check_secret(secret: str | None):
    if secret != INGEST_SECRET:
        raise HTTPException(status_code=401, detail="X-Ingest-Secret 不对")


def _next_workorder_id() -> str:
    if DATABASE_URL:
        n = pg_workorder_count()
    else:
        with sqlite3.connect(DEMO2_SQLITE) as con:
            n = con.execute("SELECT COUNT(*) FROM work_orders").fetchone()[0]
    return f"W{n + 1:03d}"


@app.get("/health")
def health():
    return {"ok": True, "backend": backend_name(), "demo1": "57单 / 316991元（标准答案）"}


@app.post("/ingest/order")
def ingest_order(payload: dict, x_ingest_secret: str | None = Header(default=None)):
    _check_secret(x_ingest_secret)
    text = (payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="text 为空")
    result = ingest_order_text(text, sender=payload.get("sender", ""))
    if not result["ok"]:
        # 校验不通过：返回 422，进隔离，不入库。调用方（群机器人）要把 errors 发回群里让人补。
        raise HTTPException(status_code=422, detail=result)
    return result


@app.post("/ingest/repair")
def ingest_repair(payload: dict, x_ingest_secret: str | None = Header(default=None)):
    _check_secret(x_ingest_secret)
    text = (payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="text 为空")
    result = classify(text)
    wo = {
        "workorder_id": _next_workorder_id(),
        "request_id": payload.get("request_id") or _next_workorder_id().replace("W", "R"),
        "text": text,
        "device": result["device"],
        "fault": result["fault"],
        "location": result["location"],
        "urgency": result["urgency"],
        "confidence": result["confidence"],
        "dispatch": result["dispatch"],
        "status": "需复核" if result["needs_review"] else "待处理",
    }
    insert_workorder(wo)
    return {"ok": True, **wo}


@app.post("/classify")
def classify_only(payload: dict):
    text = (payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="text 为空")
    return classify(text)


@app.get("/workorders")
def list_workorders(urgency: str | None = None, device: str | None = None,
                     status: str | None = None):
    if DATABASE_URL:
        from sqlalchemy import create_engine, text
        engine = create_engine(DATABASE_URL, pool_pre_ping=True)
        with engine.connect() as con:
            rows = con.execute(text(
                "SELECT * FROM work_orders ORDER BY workorder_id")).fetchall()
        out = [dict(r._mapping) for r in rows]
    else:
        with sqlite3.connect(DEMO2_SQLITE) as con:
            con.row_factory = sqlite3.Row
            rows = con.execute("SELECT * FROM work_orders ORDER BY workorder_id").fetchall()
        out = [dict(r) for r in rows]
    if urgency:
        out = [r for r in out if r["urgency_pred"] == urgency]
    if device:
        out = [r for r in out if r["device_pred"] == device]
    if status:
        out = [r for r in out if r["status"] == status]
    return {"total": len(out), "workorders": out}


@app.patch("/workorders/{workorder_id}")
def update_workorder(workorder_id: str, payload: dict,
                     x_ingest_secret: str | None = Header(default=None)):
    _check_secret(x_ingest_secret)
    status = (payload.get("status") or "").strip()
    allowed = {"待处理", "需复核", "已派单", "处理中", "已完成", "已关闭"}
    if status not in allowed:
        raise HTTPException(status_code=400, detail=f"status 只能是 {sorted(allowed)}")
    if DATABASE_URL:
        from sqlalchemy import create_engine, text
        engine = create_engine(DATABASE_URL, pool_pre_ping=True)
        with engine.begin() as con:
            cur = con.execute(text(
                "UPDATE work_orders SET status = :s WHERE workorder_id = :w"),
                {"s": status, "w": workorder_id})
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail=f"工单 {workorder_id} 不存在")
        return {"ok": True, "workorder_id": workorder_id, "status": status}
    with sqlite3.connect(DEMO2_SQLITE) as con:
        cur = con.execute("UPDATE work_orders SET status = ? WHERE workorder_id = ?",
                          (status, workorder_id))
        con.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"工单 {workorder_id} 不存在")
    return {"ok": True, "workorder_id": workorder_id, "status": status}
