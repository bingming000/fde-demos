# 怎么跑（3 步）

## 第 1 步：装东西

```
pip install -r requirements.txt
```

## 第 2 步：建库、生成续费任务、跑测试

```
python build_data.py
python renewal.py
python test_acceptance.py
```

测试要显示“12 通过，0 失败”，才算做完。

## 第 3 步：打开看板

```
streamlit run app.py
```

打开浏览器看 http://localhost:8501 ，能看到 15 人、3 人快到期、5 条任务、92%（示例）。
