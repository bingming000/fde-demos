# FDE 学习作品集：两个能跑的 Demo

目标：去小公司做初级 FDE / AI 解决方案工程师。两个 Demo 一个练数据，一个练 AI，合起来就是能给小公司做的事：先把问题拆清楚、把口径定下来，再用 AI 搭一个能跑的工具，最后拿标准答案验证它。

## Demo 1：销售订单数据看板

小贸易公司，老板不知道到底赚了多少钱。Excel 直接求和是 582,476 元，真实有效收入只有 **316,991 元（57 单）**。

- 看板：`demo1/app.py`（Python + SQLite + Streamlit + SQL）
- 口径：只算已完成、去重、金额按数量 × 单价重算；缺失归“未知”，不编造
- 文件：问题定义、访谈提纲、PRD、校验规则、验收测试、数据字典、Ontology、手算 5 条标准答案

## Demo 2：AI 售后报修助手

小设备公司，报修靠微信发文字，没人分类派单。AI 先拆成设备 / 故障 / 位置 / 紧急程度，再生成工单、建议派单。

- 看板：`demo2/app.py`（Python + Streamlit + SQLite，模拟版分类器，可换真 LLM）
- 评估：20 条标准答案，四项合计 **79/80（98.8%）**，紧急漏判 **0 条**，唯一失败是 R012 紧急程度误判
- 文件：提示词模板 `prompt.md`、评估报告、工单库

## 本地运行

每个 Demo 目录下都有 `RUN.md`，都是 3 步：建虚拟环境、装 `requirements.txt`、`streamlit run app.py`，打开 http://localhost:8501。

## 部署到网上（给别人看）

看 `DEPLOY.md`：首选 Streamlit Community Cloud（免费），建两个 app，主文件分别是 `demo1/app.py` 和 `demo2/app.py`。部署后把链接填进 `week4/portfolio.md` 里留的空位。

## 提醒

- 数据是故意做脏的模拟数据，公开没问题。换成真实客户数据，千万别直接公开。
- SQLite 是单文件库，Demo 够用；真到多人同时写，要换 Postgres。
