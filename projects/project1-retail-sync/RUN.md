# 怎么跑 — 项目1：连锁零售库存同步（示例）

## 第 1 步：装东西

```
pip install -r requirements.txt
```

## 第 2 步：建数据 + 同步

```
python build_data.py
python sync.py
python test_acceptance.py
```

看到“通过 12，失败 0”就是对了。

## 第 3 步：打开看板

```
streamlit run app.py
```

浏览器打开 http://localhost:8501 就能看到。
看板里可以点“模拟下单”：够库存就扣掉，不够就弹出企业微信样式的提醒（模拟，不是真微信）。

> 提醒：所有数字都是示例，不是真实业务。
