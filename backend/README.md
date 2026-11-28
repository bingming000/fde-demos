# 后端升级：微信群 → 后台数据库 → 实时看板 / 工单

> 状态：方案 + 代码骨架已写好，可在本地用 SQLite 跑通全流程；接真实 Postgres 和真实微信群，还差两样东西要你自己去开：① 一个免费 Postgres（Neon / Supabase），② 一个企业微信（推荐）或继续用个人微信群手动转发。
> 原来的两个已部署看板不受影响，`demo1/app.py` / `demo2/app.py` 一个字没改。

## 先说实话：个人微信群不能直接实时同步

这是整个方案里最重要的一句，先讲清楚，免得你白折腾：

- **个人微信群没有官方 API。** 微信不开放“读群消息、自动收群消息”的接口。网上那些 itchat / WeChaty / 挂一个微信号自动收消息的办法，都是非官方的，号容易被封，消息也经常断，不适合拿来做公司的订单系统。
- **企业微信（企业微信）有官方 API。** 这是小公司最现实的路：把下单群 / 报修群从个人微信搬到企业微信，群里加一个机器人 / 应用，消息进来就推到你的 API，你的 API 再写库。官方、稳定、不会封号。

所以分两条路，你现在就能用的，和以后要搬的：

| 路 | 怎么做 | 实时性 | 适合 |
|---|---|---|---|
| A. 现在就能用（个人微信群） | 群里有人发订单 / 报修，转发给企业微信机器人，或粘贴到本仓库的入口（`backend/api.py` 的 `/ingest/order` / `/ingest/repair`，或 Streamlit 的粘贴框），再进库 | 转发后几秒进库，看板 30 秒内刷新 | 今天就能跑通，不用等任何人审批 |
| B. 正式（企业微信） | 企业微信群 → 群机器人 / 回调 → `POST /wechat/order`、`/wechat/repair` → 校验 → 写 Postgres → 看板实时刷新 | 消息到库几秒，看板 30 秒内刷新 | 公司正式用，长期稳定 |

不要在 A 上花时间去“破解”个人微信，那条路走不通。A 是过渡，B 是终点。

## 目标架构

```
微信群（个人微信：转发/粘贴；企业微信：机器人回调）
        ↓ POST /ingest/order 或 /ingest/repair（带一个共享密钥）
   backend/api.py（FastAPI）
        ↓ 1) 解析  2) validate.py 校验  3) 去重/金额重算
   Postgres（DATABASE_URL；本地没配时自动回落到 SQLite demo1.db/demo2.db）
        ↓ 只读
   demo1/app_realtime.py（30 秒自动刷新） / demo2/app.py（工单列表）
        ↓ 状态回写
   企业微信 / OA：派单、接单、完工，状态再推回群里
```

关键原则（和 Demo 1 / Demo 2 的口径一致）：
- 金额永远由系统重算 `数量 × 单价`，群里写的金额只用来比对，不采信。
- 重复 `order_id` 只算一次，重复导入进隔离区，不入库。
- 缺客户 / 缺日期 / 缺付款：新单直接拦截不入库，返回错误让人补齐；历史脏数据才进“未知”桶。
- 看板只读数据库，写库只走 API。不要让 Streamlit 直接连生产库去写。

## 微信群里的消息长什么样（约定格式）

群里说话是自由文本，必须先定一个格式，不然 AI / 解析器猜不准。先推下面这个格式，群里发的人照着发，解析成功率最高：

**Demo 1 下单（每单发一条）：**
```
下单：罗丹 电视 2台 4299 微信 已完成
下单：吴敏 空调 1台 4199 支付宝 待发货
```
字段顺序：`下单：客户名 产品 数量 单价 付款方式 状态`
- 客户名：必须是客户表里的名字，或写客户号如 `C005`；写错 / 写重名（两个李娜）会进复核，不自动入库。
- 产品：只能是 空调/冰箱/洗衣机/电视/热水器/风扇。
- 状态：只能是 已完成/已退货/已取消/待发货。没写状态默认“待发货”。
- 付款方式：微信/支付宝/银行卡/现金/赊账/月结，没写就拦截，让他补。

**Demo 2 报修（自由文本，不用格式）：**
```
二楼那台空调又不制冷了，嗡嗡响
四楼洗衣机洗到一半就停了，重启也没用
```
报修不用格式，`classifier.py` 会拆成设备 / 故障 / 位置 / 紧急程度，拿不准的进复核。

## 文件清单

```
backend/
  README.md                  ← 本文件
  db.py                      ← 数据库抽象：有 DATABASE_URL 用 Postgres，否则回落 SQLite
  ingest_wechat.py           ← 解析群消息 + 校验 + 入库（Demo 1 用）
  api.py                     ← FastAPI：/ingest/order、/ingest/repair、/classify、/workorders
  migrate_to_postgres.py     ← 把 demo1.db / demo2.db 的数据搬到 Postgres
  requirements.txt           ← fastapi、uvicorn、sqlalchemy、psycopg
  .env.example               ← DATABASE_URL、INGEST_SECRET 怎么填
  docker-compose.yml         ← 本地起一个 Postgres 练手
demo1/app_realtime.py        ← Demo 1 实时版看板：Postgres + 30 秒自动刷新，原 app.py 不动
```

## 第 1 步：本地跑通（不用 Postgres，不用微信，今天就能做）

```bash
cd backend
pip install -r requirements.txt
# 用 SQLite 回落模式启动 API（不配 DATABASE_URL 就是 SQLite）
uvicorn api:app --reload --port 8000
```

再开一个终端，模拟群里发来一条下单：

```bash
curl -X POST http://127.0.0.1:8000/ingest/order \
  -H "Content-Type: application/json" \
  -H "X-Ingest-Secret: demo-secret" \
  -d '{"text": "下单：罗丹 电视 2台 4299 微信 已完成", "sender": "销售小王", "source": "wechat-group"}'
```

成功返回 `{"ok": true, "order_id": "W...", "total_amount": 8598}`；
失败（比如缺付款、产品写错、重复单）返回 `{"ok": false, "errors": [...]}`，那条进隔离，不入库。

报修同理：

```bash
curl -X POST http://127.0.0.1:8000/ingest/repair \
  -H "Content-Type: application/json" \
  -H "X-Ingest-Secret: demo-secret" \
  -d '{"text": "二楼那台空调又不制冷了，嗡嗡响", "sender": "客户", "source": "wechat-group"}'
```

## 第 2 步：换成 Postgres（免费的就行）

1. 去 Neon（neon.tech）或 Supabase 免费建一个 Postgres，复制连接串，格式是：
   `postgresql://用户:密码@主机:5432/数据库?sslmode=require`
2. 在 Streamlit Cloud 的 Secrets 里，和本地 `.env` 里，都填：
   ```
   DATABASE_URL=postgresql://...
   INGEST_SECRET=你自己定的一串密码
   ```
3. 跑迁移，把现在的 57 单 / 20 工单搬过去：
   ```bash
   python migrate_to_postgres.py
   ```
   迁移完核对：Demo 1 仍是 57 单 / 316,991 元，Demo 2 仍是 20 条工单。
4. 本地练手不想用云数据库，就用 `docker compose up -d`，它会在本地起一个 Postgres，连接串在 `.env.example` 里写好了。

SQLite 回落是故意留的：没配 `DATABASE_URL` 时，`db.py` 自动用原来的 `demo1.db` / `demo2.db`，已部署的两个看板不会因为这次升级就挂掉。

## 第 3 步：Demo 1 实时同步

实时 = 两件事加起来，不是只有看板刷新：

1. **入库实时**：群消息 → API → 校验 → 写 Postgres，几秒完成。上面第 1 步的 `curl` 就是这一步。
2. **看板实时**：`demo1/app_realtime.py` 每 30 秒自动重新读库（`st_autorefresh`，可关），不用人点刷新。新单进来，30 秒内 KPI 就会变。

跑实时版：

```bash
cd demo1
streamlit run app_realtime.py --server.port 8501
```

部署到 Streamlit Cloud 时，主文件改成 `demo1/app_realtime.py`，Secrets 里填 `DATABASE_URL`，就和原来一样部署。

注意：实时版默认筛选还是 2026/10/01–2026/11/25，新单的日期如果超出这个范围，KPI 不会变——要先把日期筛选拉到今天，或把默认值改成最近 30 天。`app_realtime.py` 里已经把默认值改成“最近 30 天”了。

## 第 4 步：Demo 2 继续推进

Demo 2 现在缺的不是分类，是“进来”和“出去”两头：

| 环节 | 现在 | 推进后 |
|---|---|---|
| 进来 | Streamlit 粘贴框手动贴 | 微信群 → `POST /ingest/repair` 自动进，分类完直接生成工单 |
| 分类 | 模拟版关键词 `classifier.py` | 先保留模拟版，`prompt.md` 已写好，有 Key 后把 `classify()` 换成调 LLM，接口不变 |
| 派单 | 看板上显示“建议派单” | API 返回 `dispatch`，写进工单表；紧急单同时推给对应师傅（企业微信消息 / 短信，先做企业微信） |
| 跟进 | 看板上筛状态 | `PATCH /workorders/{id}` 改状态：待处理 → 已派单 → 处理中 → 已完成；状态变了推回群里告诉客户 |
| 复核 | 唯一一条 R010 进复核 | 设备未知 / 置信度低的自动进复核队列，人工在看板上点“确认设备”后才能派单 |

先做“进来 + 生成工单 + 改状态”这三步，通知（推给师傅）最后做，因为通知要接企业微信的发消息 API，要先有企业微信账号。

## 安全清单（接生产前必须做完）

- [ ] `INGEST_SECRET`：API 的共享密钥，群机器人回调和转发工具都要带这个头，没带的一律拒绝。不要用 `demo-secret` 上生产。
- [ ] 数据库账号分开：看板用只读账号，API 用读写账号，不要共用一个超级账号。
- [ ] 先在测试库跑一遍迁移，核对 57 单 / 316,991 元 / 20 工单都对，再切生产库。
- [ ] 真实客户数据不要公开部署，Streamlit 应用要设成私有，或加密码（Streamlit 的 `st.login` / Secrets 里放密码）。
- [ ] 个人微信群不要用非官方机器人去自动收消息，会封号。正式用企业微信。
