# 部署：让别人也能打开两个 Demo

> 2026-11-28 已核对：两个 `app.py` 用的都是相对路径找数据库（`Path(__file__).parent / "demo1.db"` / `"demo2.db"`），
> `demo1.db`、`demo2.db` 都在仓库里，Demo 1 打开应显示 57 单 / 316,991 元，Demo 2 应显示 20 条工单。
> 两个看板都只读数据库、不写库，所以挂到网上别人点一点也不会改坏数据。数据是故意做脏的模拟数据，公开没问题。

## 首选：Streamlit Community Cloud（免费，投简历用这个）

1. 在 GitHub 新建一个仓库，例如 `fde-demos`，把整个 `fde-learning/` 的内容推上去。
   本目录已有 `.gitignore`，照下面“提交清单”推就行。
2. 打开 <https://share.streamlit.io>，用 GitHub 账号登录，点 **Create app**。
3. Demo 1 填：Repository 选你的仓库，Branch 选 `main`，Main file path 填 `demo1/app.py`，点 Deploy。
   等它装完依赖，得到一个链接，例如 `https://xxx-demo1.streamlit.app`。
4. 再建第二个 app，同样步骤，Main file path 填 `demo2/app.py`，得到第二个链接。
5. 打开两个链接各点一遍核对：
   - Demo 1：有效收入 **316,991 元**、**57 单**，Top 1 是“未知客户”31,188 元。
   - Demo 2：工单 **20 条**，紧急 **7 条**，需复核 **1 条**；粘贴“二楼那台空调又不制冷了，嗡嗡响”能出分类结果。
6. 把两个链接贴进简历 / 作品集（`week4/portfolio.md` 里留了填空位）。

不用填 Secrets，不用 Key，两个 Demo 现在都是模拟版 / 本地数据。

## 提交清单：推这些，不要推这些

推上去（必须有，否则云上打不开）：
- `demo1/app.py`、`demo1/requirements.txt`、`demo1/demo1.db`、`demo1/data_clean/orders_quarantine.csv`
- `demo2/app.py`、`demo2/requirements.txt`、`demo2/demo2.db`、`demo2/classifier.py`、`demo2/prompt.md`
- `demo1/data/`、`demo2/data/`（原始数据，方便别人复现）
- `README` / `RUN.md` / `DEPLOY.md` 等说明文档

不要推：`.venv/`、`__pycache__/`、`*.pyc`（`.gitignore` 已拦住）。

**注意：`demo1.db` / `demo2.db` 一定要推。** 别看它们是 `.db` 就顺手忽略——看板的数据全在里面，
不推云上会报错。如果云上提示数据库不存在，先在本地跑
`python build_clean_data.py`（Demo 1）或 `python build_workorders.py`（Demo 2）重新生成，再提交。

## 其他两种办法（不用云，临时演示用）

**同一 WiFi 给同事看：**
```bash
cd demo1
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```
把你电脑的局域网 IP 发给对方，如 `http://192.168.1.10:8501`。Demo 2 换端口 8502。
缺点：你电脑关了就打不开，出了这个 WiFi 也看不了。

**临时给外网的人看一次（比如远程面试官）：**
```bash
ngrok http 8501
```
得到一个临时公网链接发过去就行，电脑关了链接就失效。不适合长期挂着。

## 如果部署后数字对不上

先看是不是口径问题，再按这个顺序查：
1. 链接打开后 KPI 是不是 57 单 / 316,991 元（Demo 1）或 20 条工单（Demo 2）；
2. 不是：检查仓库里有没有 `demo1.db` / `demo2.db`；
3. 还是不对：在本地重新跑一遍 `streamlit run app.py`，确认本地是对的，再重新部署。

## 提醒

- 以后换成真实客户数据，千万别直接公开：要加密码，或只给指定的人看。
- SQLite 是单文件库，Demo 够用；真到多人同时写，要换 Postgres。Streamlit 本身适合做内部工具，不是高并发网站。
