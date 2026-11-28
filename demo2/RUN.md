# Demo 2：本地运行说明

## 在你电脑上跑（3 步）

需要：Python 3.10 以上。不用 Key 就能跑，分类器现在是模拟版。

```bash
cd demo2
python -m venv .venv
# Windows：
.venv\Scripts\activate
# Mac / Linux：
source .venv/bin/activate

pip install -r requirements.txt
python build_workorders.py
python evaluate.py
streamlit run app.py
```

浏览器会自动打开 http://localhost:8501 。

## 部署到网上，让别人也能打开

见 `../DEPLOY.md`：首选 Streamlit Community Cloud（免费），推到 GitHub 后建两个 app，
Main file path 分别填 `demo1/app.py` 和 `demo2/app.py`。
**`demo2.db` 一定要一起提交**，工单数据全在里面；`.gitignore` 已配好，不会把它忽略掉。
部署后核对：工单 20 条，紧急 7 条，需复核 1 条。

## 我这边已验证通过（2026-11-28）

- `python build_workorders.py`：工单 20 条，需复核 1 条，紧急（预测）7 条
- `python evaluate.py`：设备 20/20，故障 20/20，紧急程度 19/20，位置 20/20，四项合计 79/80（98.8%），紧急漏判 0 条
- Streamlit 启动成功，`http://127.0.0.1:8501/` 返回 HTTP 200（验证时用的是临时虚拟环境，跑完已删）

## 换真 LLM（以后有 Key 再做）

1. 按 `prompt.md` 里的模板调大模型，输入报修文字，输出 JSON。
2. 把 `classifier.py` 里的 `classify()` 换成调 LLM 的版本，保持输出格式一样：`device / fault / location / urgency / confidence / dispatch / needs_review`。
3. 重新跑 `python build_workorders.py` 和 `python evaluate.py`，用同一份 20 条比分数有没有进步。

## 如果启动报错

- `ModuleNotFoundError: No module named 'streamlit'`：先激活虚拟环境，再装 requirements。
- `demo2.db 不存在`：先跑 `python build_workorders.py`。
- 端口被占用：`streamlit run app.py --server.port 8502`。
