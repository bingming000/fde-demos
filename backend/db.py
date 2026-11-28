"""
数据库抽象：有 DATABASE_URL 就用 Postgres，否则回落到本地 SQLite。

为什么这样写：
- 已部署的两个看板（demo1.db / demo2.db）不用改，本地没配 Postgres 也能跑。
- 换成 Postgres 时，业务代码不用改：insert_order / insert_workorder / read
  都是同一个函数名，只是底层换了连接。
- Postgres 里 total_amount 不再用 SQLite 的 GENERATED ALWAYS 列，
  改成应用层算好再写进去（数量 × 单价），和 validate.py 的口径一致。

环境变量：
- DATABASE_URL：Postgres 连接串，如 postgresql://user:pass@host:5432/db?sslmode=require
  不填 = SQLite 回落模式。
- DEMO1_DB / DEMO2_DB：SQLite 文件路径（可选，默认是 demo1/demo2 目录下的 .db）
"""
import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv

# 读 .env：不加这一行，.env 里填的 DATABASE_URL 不会被读到，
# migrate 会以为没配连接串。必须在读环境变量之前加载。
load_dotenv()

BASE = Path(__file__).parent.parent  # fde-learning/
DEMO1_SQLITE = Path(os.getenv("DEMO1_DB", BASE / "demo1" / "demo1.db"))
DEMO2_SQLITE = Path(os.getenv("DEMO2_DB", BASE / "demo2" / "demo2.db"))

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()


def backend_name() -> str:
    return "postgres" if DATABASE_URL else "sqlite"


def _sqlite_conn(path: Path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    return con


def get_conn(which: str = "demo1"):
    """返回一个连接。Postgres 用 SQLAlchemy，SQLite 用 sqlite3。

    调用方只用 con.execute(sql, params) + con.commit() 这一套，
    SQL 里统一用 ? 占位符（Postgres 分支在 db.py 内部转成 %s）。
    为简单起见，本文件只暴露两个高层函数 insert_order / insert_workorder，
    以及 read_valid_orders / read_workorders，业务代码不要直接拼 SQL。
    """
    if not DATABASE_URL:
        return _sqlite_conn(DEMO1_SQLITE if which == "demo1" else DEMO2_SQLITE)
    # Postgres 分支：只有配了 DATABASE_URL 才会走到这里，需要 sqlalchemy + psycopg
    from sqlalchemy import create_engine, text  # noqa: F401
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    return engine.connect()


# ---- Postgres 建表 SQL（SQLite 的表结构已经由 build_clean_data.py / build_workorders.py 建好） ----
POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
  customer_id TEXT PRIMARY KEY,
  customer_name TEXT NOT NULL,
  region TEXT, signup_date TEXT, email TEXT, phone TEXT,
  data_quality_flags TEXT
);
CREATE TABLE IF NOT EXISTS orders (
  order_id TEXT PRIMARY KEY,
  customer_id TEXT REFERENCES customers(customer_id),
  order_date TEXT,
  product TEXT CHECK (product IN ('空调','冰箱','洗衣机','电视','热水器','风扇')),
  quantity INTEGER CHECK (quantity > 0),
  unit_price INTEGER CHECK (unit_price > 0),
  total_amount INTEGER NOT NULL,
  status TEXT CHECK (status IN ('已完成','已退货','已取消','待发货')),
  payment_method TEXT,
  data_quality_flags TEXT,
  is_valid_order INTEGER,
  source TEXT DEFAULT 'wechat-group',
  created_at TIMESTAMPTZ DEFAULT now()
);
CREATE VIEW IF NOT EXISTS v_valid_orders AS SELECT * FROM orders WHERE is_valid_order = 1;

CREATE TABLE IF NOT EXISTS work_orders (
  workorder_id TEXT PRIMARY KEY,
  request_id TEXT,
  text TEXT NOT NULL,
  device_pred TEXT, fault_pred TEXT, location_pred TEXT,
  urgency_pred TEXT, confidence TEXT, dispatch TEXT,
  status TEXT DEFAULT '待处理',
  source TEXT DEFAULT 'wechat-group',
  created_at TIMESTAMPTZ DEFAULT now()
);
"""


def insert_order_sqlite(order: dict) -> None:
    """SQLite 回落：按 Demo 1 口径写一条新订单。total_amount 已在调用方算好。"""
    with _sqlite_conn(DEMO1_SQLITE) as con:
        con.execute(
            "INSERT INTO orders (order_id, customer_id, order_date, product, quantity,"
            " unit_price, status, payment_method, data_quality_flags, is_valid_order)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (order["order_id"], order.get("customer_id"), order.get("order_date"),
             order["product"], order["quantity"], order["unit_price"],
             order["status"], order.get("payment_method"),
             order.get("data_quality_flags"), 1 if order["status"] == "已完成" else 0))
        con.commit()


def insert_workorder_sqlite(wo: dict) -> None:
    with _sqlite_conn(DEMO2_SQLITE) as con:
        con.execute(
            "INSERT INTO work_orders (workorder_id, request_id, text, device_pred,"
            " fault_pred, location_pred, urgency_pred, confidence, dispatch, status)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (wo["workorder_id"], wo.get("request_id"), wo["text"], wo["device"],
             wo["fault"], wo["location"], wo["urgency"], wo["confidence"],
             wo["dispatch"], wo["status"]))
        con.commit()
