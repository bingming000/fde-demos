# 怎么跑 — 项目1：连锁零售库存同步（示例）

> 本地模拟中间层 (示例)：没有真接 ERP / 小程序 / 企业微信接口，
> 订单是示例数据，同步逻辑用 Python 函数模拟。

## 第 1 步：装东西

Windows（CMD / PowerShell）：
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Linux / Mac：
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

装不上或太慢时，加阿里云镜像：
```
pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
```

## 第 2 步：建数据 + 同步

```
python build_data.py
python sync.py
python test_acceptance.py
```

看到“通过 12，失败 0”就是对了。
测试在临时目录里重建一份干净库再查，真库不动，
看板里点了“模拟下单”也不会把它搞坏。

## 第 3 步：打开看板

```
streamlit run app.py
```

浏览器打开 http://localhost:8501 就能看到。
看板里可以点“模拟下单”：够库存就扣掉，不够就弹出企业微信样式的提醒（模拟，不是真微信）。

> 提醒：所有数字都是示例，不是真实业务。
