# 作品集总览 + 投递清单

## 两个 Demo 一句话

| Demo | 一句话 | 技术 | 关键数字 |
|---|---|---|---|
| Demo 1：销售订单数据看板 | 小贸易公司老板不知道赚了多少钱，我做了个看板算清楚 | Python + SQLite + Streamlit + SQL，现已升级到 Postgres（Supabase）实时版 | 有效收入 316,991 元，57 单；Excel 多算 265,485 元；实时版入库一单后变 58 单、325,589 元 |
| Demo 2：AI 售后报修助手 | 客户微信报修没人分类派单，我让 AI 先拆单、再派单 | Python + Streamlit + SQLite，模拟版分类器（可换真 LLM） | 20 条评估 79/80，98.8%；紧急漏判 0 条 |

## 文件清单（面试时能打开的）

Demo 1（`workspace/fde-learning/demo1/`）：
- `app.py` + `requirements.txt` + `RUN.md`：本地跑看板
- `demo1.db`：清洗后的库，111 行 clean + 隔离 5 行
- `problem-definition.md`：一页问题定义
- `validation-rules.md`：校验规则清单，第 8 节是验收结果
- `acceptance_test_report.md`：12 项验收，11 通过 + 1 附条件通过
- `data-dictionary.md` + `ontology.md`：数据字典和业务对象图
- `hand-calculated-answers.md`：手算 5 条标准答案，合计 22,688 元

Demo 2（`workspace/fde-learning/demo2/`）：
- `app.py` + `requirements.txt` + `RUN.md`：本地跑工单看板
- `data/repair_requests.csv`：20 条带标准答案的报修
- `classifier.py` + `prompt.md`：模拟版分类器 + 真 LLM 提示词模板
- `demo2.db`：20 条工单，紧急 7 条，需复核 1 条
- `eval_report.md`：评估报告，79/80，唯一失败 R012

## 简历上怎么写（直接抄，数字不要改）

**Demo 1：**
- 为小贸易公司搭建销售订单数据看板（Python + SQLite + Streamlit），定义有效订单口径（只算已完成、去重、金额按数量×单价重算），纠正 Excel 多算的 265,485 元，得到有效收入 316,991 元（57 单）。
- 后升级到实时版：数据搬到 Postgres（Supabase），看板 30 秒自动刷新，微信群下单消息粘贴进来点“入库”即可入库，实测入库一单后变 58 单、325,589 元。
- 清洗 116 行订单数据：去重 3 组重复单，纠正 7 单金额错误，隔离 5 行（重复 + 数量异常），缺失数据归入“未知客户 / 未知日期”单独公示，其中未知客户有效收入 31,188 元为 Top 1。
- 编写 30+ 条校验规则并做验收测试（12 项，11 通过 + 1 附条件通过），新单缺客户、缺付款、数量异常、重复单均可拦截。

**Demo 2：**
- 为小设备公司搭建 AI 售后报修助手，AI 从微信报修文字中提取设备 / 故障 / 位置 / 紧急程度，自动生成工单并建议派单，拿不准的进人工复核。
- 自建 20 条带标准答案的评估集，模拟版分类器四项合计 79/80（98.8%），紧急漏判 0 条；唯一失败为 R012 紧急程度误判，已在评估报告中记录原因。
- 设计部署方案：聊天软件做入口、OA 做后台，Streamlit 看板作为轻量 OA；分类器接口与真 LLM 版一致，提示词模板已就绪。

## 目标岗位（小公司，先投这些名字）

- Forward Deployed Engineer（初级）
- AI 解决方案工程师 / AI 应用工程师
- 数据工程师（初级）/ 数字化专员
- AI 落地 / AI 实施工程师

投的时候不要只看名字，看 JD 里有没有这三句：客户沟通、脏数据处理、一周内交付内部工具。有这三句的，就是对口的。

## 投递前检查清单

- [ ] 两个 Demo 在本地都能跑起来（各跑一次 `streamlit run app.py`，确认 HTTP 200）
- [ ] 两个 Demo 已按 `DEPLOY.md` 部署到 Streamlit Cloud，简历里贴上链接（部署后填）：
  - Demo 1 链接：https://fde-demos-hqq3yq4p6enkfxzodzjyjt.streamlit.app/（核对：57 单 / 316,991 元）
  - Demo 1 实时版链接：https://fde-demos-ijz7zfdqtxctyqmdch4aa2.streamlit.app/（核对：57 单 / 316,991 元，入库一单后变 58 单 / 325,589 元，后端 Postgres / Supabase）
  - Demo 2 链接：https://fde-demos-athvo8ekyx2yfj8av8s9tp.streamlit.app/（核对：20 条工单，紧急 7 条）
- [ ] 能不看稿讲出 Demo 1 的 3 个数字：316,991、57、265,485
- [ ] 能不看稿讲出 Demo 2 的 3 个数字：79/80、19/20、紧急漏判 0
- [ ] 能讲出 1 个失败案例：Demo 1 的 T10 附条件通过，Demo 2 的 R012
- [ ] 简历里没有写“精通 Python/SQL”，写的是“能读懂关键代码、能改、能调，用 AI 协作 + 手算验证”
- [ ] 每个 Demo 都准备了一段 5 分钟演示（见 `demo-script-demo1.md` / `demo-script-demo2.md`）

## 4 周复盘

- **第 1 周：** 业务 + 数据，定义什么是对。产出：流程图、问题定义、口径。
- **第 2 周：** AI 协作与验证。产出：校验规则、验收测试、评估方法。
- **第 3 周：** 代码密集，Demo 1 落地。产出：数据字典、Ontology、手算答案、看板。
- **第 4 周：** Demo 2 + 收尾。产出：报修助手、评估报告、演示脚本、面试讲法、这份作品集。

**还弱的地方（诚实写，不要藏）：**
- Python / SQL 从零手写还慢，现在是“能读、能改、能调”，下一步要练的是窗口函数、CTE 和真 LLM 接入。
- Demo 2 的 20 条是编的、比较干净的例子，真实微信消息会更杂，分数会掉。换真 LLM 后要重新评估。
- 没有真实客户、真实生产数据。面试时不要说“这是给真实客户做的”，要说“这是按真实小公司的场景做的模拟项目，数据是故意做脏的，口径和评估都是真的”。
