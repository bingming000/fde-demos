# Demo 1：Ontology 图 — 业务对象长什么样，谁跟谁有关系

日期：2026-11-28 | 对应数据字典：`data-dictionary.md` | 口径：有效订单 = 已完成，去重，金额 = 数量 × 单价

## 1. 图（Mermaid，复制到支持 Mermaid 的工具里就能看）

```mermaid
flowchart TD
    Customer["客户 Customer\ncustomer_id 主键\n30 人"]
    Order["订单 Order\norder_id 主键\nclean 111 单"]
    Product["商品 Product\n6 种：电视 / 洗衣机 /\n热水器 / 风扇 / 冰箱 / 空调"]
    Payment["付款 Payment\n付款方式 + 付款状态\n（原表只有方式，没有状态）"]
    Status["订单状态 Status\n已完成 / 已退货 /\n已取消 / 待发货"]
    Region["地区 Region\n华东 / 华北 / 华南 / 华西"]
    ValidOrder["有效订单 Valid Order\nis_valid_order = 1\n57 单，316,991 元"]
    Unknown["未知 Unknown\n未知客户 / 未知日期\n不是错误，是一个分组"]

    Customer -- "下单 places\n1 个客户 : 多单" --> Order
    Order -- "包含 contains\n1 单 : 1 种商品\n（本数据每单只有 1 种商品）" --> Product
    Order -- "有 has" --> Payment
    Order -- "处于 in" --> Status
    Customer -- "属于 belongs to" --> Region
    Order -- "是 is\nstatus = 已完成" --> ValidOrder
    Order -- "缺失时归入 falls back to" --> Unknown

    Customer -. "重名但不是同一人\n李娜 x7，靠 ID 区分" .-> Customer
    Order -. "重复是导入错误\nO1005 / O1020 / O1033" .-> Order
```

文字版流程（和之前流程图同一条线）：

```
客户 --下单--> 订单 --包含--> 商品
                |--处于--> 状态（已完成 / 待发货 / 已取消 / 已退货）
                |--有--> 付款（方式 + 状态）
客户 --属于--> 地区
订单 --是--> 有效订单（只当状态 = 已完成时）
订单 --缺客户/缺日期--> 未知客户 / 未知日期
```

## 2. 业务对象表：每个对象是什么、有哪些属性、谁是主键

| 对象 | 主键 | 关键属性 | 数量（实测） | 说明 |
|---|---|---|---|---|
| 客户 Customer | customer_id | customer_name、region、signup_date、email、phone | 30 人 | 人，不是名字。李娜有 7 个不同 ID，名字不能当主键 |
| 订单 Order | order_id | customer_id、order_date、product、quantity、unit_price、total_amount、status、payment_method | clean 111 单 | 一单只含 1 种商品、1 个数量、1 个单价。本数据里没有一单多商品的情况 |
| 商品 Product | product 名称 | unit_price（不固定） | 6 种 | 不是一张独立表，是订单里的枚举值。同一商品单价不统一：电视 4199 / 4299 / 4399，需确认是型号还是调价 |
| 付款 Payment | （订单的一部分，不是独立表） | payment_method、payment_status | 方式 3 种 + 缺失 33 单 | 原表缺 payment_status 列，这是设计缺陷。新系统要把“怎么付”和“付没付”分开 |
| 订单状态 Status | status 值 | — | 4 种 | 不是自由文本。流转：待发货 → 已完成 / 已取消 / 已退货；已完成 → 已退货；终态不能再变 |
| 地区 Region | region 值 | — | 4 个 + 缺失 1 人 | 客户的属性，不是订单的属性。按地区算收入要先 JOIN 客户表 |
| 有效订单 Valid Order | order_id（同订单） | total_amount、order_date、customer_id | 57 单 | 不是新表，是订单的一个子集 / 视图 `v_valid_orders`。所有收入指标只对它算 |
| 未知 Unknown | — | — | 未知客户 6 单有效、未知日期 4 单有效 | 不是脏数据要删掉，是一个正式分组。未知客户有效收入 31,188 元，是 Top 1，比 C005 的 31,089 元还高 |

## 3. 关系表：谁跟谁是 1 对多，还是多对多

| 关系 | 类型 | 读法 | 反例 / 注意点 |
|---|---|---|---|
| 客户 — 订单 | 1 : 多 | 1 个客户可以下多单；1 单只属于 1 个客户 | 缺客户的 9 单不属于任何客户，只能归“未知客户”，不能硬塞给同名的人。C018、C029 有 0 单 |
| 订单 — 商品 | 多 : 1（本数据） | 多单可以买同一种商品；1 单只有 1 种商品 | 如果以后出现一单多商品，要拆成订单行表 Order Line，现在不用 |
| 订单 — 付款 | 1 : 1 | 1 单对应 1 次付款方式 | 1 单缺付款方式 ≠ 没付。赊账、月结、分期以后要单独建模，现在先用 payment_method = 赊账 / 月结 + payment_status = 赊账待收表达 |
| 订单 — 状态 | 1 : 1（在某一时刻） | 1 单在某一时刻只有 1 个状态 | 状态会变，但变的过程要留痕。现在原表只有当前状态，没有状态历史表，退货原因、操作人、时间都丢了 |
| 客户 — 地区 | 多 : 1 | 多个客户属于同一地区；1 个客户只有 1 个地区 | C014 缺地区，不能按地区算，只能放“未知地区” |
| 订单 — 有效订单 | 1 : 0/1 | 1 单要么是有效订单，要么不是 | 有效 = 已完成。待发货 20 单以后可能变有效，现在不算；已退货 20 单、已取消 14 单永远不算 |

## 4. 三个最容易错的建模点（面试时能讲的点）

1. **不要把“人”建成“名字”。** 客户对象的主键是 `customer_id`，`customer_name` 只是属性。按名字 JOIN 会把 7 个李娜算成一个人，Top 客户全错。
2. **不要把“金额”建成“输入”。** `total_amount` 是派生属性，= 数量 × 单价。原表把它存成手填字段，才会出现 7 单各多算 100 元。正确做法是生成列，见 `demo1.db`。
3. **不要把“未知”删掉。** 未知客户、未知日期是真实存在的分组，删掉它们收入就少了 31,188 元和 27,290 元，而且老板永远不知道有多少收入是算不清来路的。正确做法是单独成组、单独公示。

## 5. 从 Ontology 到看板：每个看板数字对应哪个对象和关系

| 看板上的数 | 怎么算（SQL 思路） | 对应对象 |
|---|---|---|
| 有效收入 316,991 元 | `SUM(total_amount) FROM v_valid_orders` | 有效订单 |
| 有效订单数 57 单 | `COUNT(*) FROM v_valid_orders` | 有效订单 |
| Top 客户 | `GROUP BY customer_id`，空值成组叫“未知客户” | 客户 — 订单（1 : 多） |
| 按地区收入 | `JOIN customers ON customer_id` 再 `GROUP BY region` | 客户 — 地区 |
| 按时间收入 | `GROUP BY order_date`，空值成组叫“未知日期” | 订单 — 日期 |
| 异常订单清单 | `WHERE data_quality_flags IS NOT NULL` | 订单 + 旗标 |
| 隔离区 | `orders_quarantine.csv`，5 行 | 订单（重复 / 数量异常） |
