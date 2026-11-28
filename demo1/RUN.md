# Demo 1：本地运行说明

## 在你电脑上跑（3 步）

需要：Python 3.10 以上。

```bash
cd demo1
python -m venv .venv
# Windows：
.venv\Scripts\activate
# Mac / Linux：
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

浏览器会自动打开 http://localhost:8501 。如果没自动打开，手动复制这个地址到浏览器。

## 部署到网上，让别人也能打开

见 `../DEPLOY.md`：首选 Streamlit Community Cloud（免费），推到 GitHub 后建两个 app，
Main file path 分别填 `demo1/app.py` 和 `demo2/app.py`。
**`demo1.db` 一定要一起提交**，看板的数据全在里面；`.gitignore` 已配好，不会把它忽略掉。
部署后核对：有效收入 316,991 元、57 单，Top 1 是“未知客户”31,188 元。

## 我这边已验证通过（2026-11-28）

- `python -m py_compile app.py` 通过
- Streamlit 1.67.0 启动成功，`http://127.0.0.1:8501/` 返回 HTTP 200
- 默认筛选（2026-10-01 至 2026-11-25，客户全部）下 KPI：
  - 有效收入 **316,991 元**
  - 有效订单数 **57 单**
  - 平均客单价 5,561 元（316,991 ÷ 57）
  - Top 客户第 1 名是“未知客户”，6 单，31,188 元

## 看板里有什么

- KPI：有效收入、有效订单数、平均客单价、涉及客户数
- 每日有效收入趋势（未知日期的 4 单共 27,290 元不进趋势图，但计入 KPI）
- Top 客户 Top 10（未知客户单独成组）
- 按产品 / 付款方式 / 地区拆分（地区要 JOIN 客户表）
- 有效订单明细 + 有数据质量旗标的异常订单清单 + 隔离区 5 行
- 手算标准答案对照：O1068、O1033、O1069、O1040、O1086，合计 22,688 元

## 如果启动报错

- `ModuleNotFoundError: No module named 'streamlit'`：说明没进虚拟环境，先执行上面激活虚拟环境那一步，再装 requirements。
- `demo1.db 不存在`：先跑 `python build_clean_data.py`，它会从 `data/` 重新生成 `demo1.db` 和 `data_clean/`。
- 端口被占用：换个端口跑，`streamlit run app.py --server.port 8502`。
