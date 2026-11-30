# Project 2：仓库调度看板 — 本地运行（3 步）

示例项目，不是真实公司。数据全部是示例。

## 第 1 步：进这个文件夹

```bash
cd ~/workspace/fde-learning/projects/project2-warehouse-dispatch
```

## 第 2 步：装东西 + 生成数据

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python build_data.py
python test_acceptance.py
```

看到“全部通过”才算数。

## 第 3 步：打开看板

```bash
streamlit run app.py
```

浏览器打开 http://localhost:8501 。

看板里能点：
- “ERP 新来一笔出库单”：自动生成一张配送单并派司机。
- “推进到下一步”：最早没签收的那张单，出库 → 配送中 → 已签收。

## 如果报错

- `找不到 project2.db`：先跑 `python build_data.py`。
- `No module named 'streamlit'`：没进虚拟环境，先跑 `source .venv/bin/activate`。
- 端口被占：换个端口，`streamlit run app.py --server.port 8502`。
