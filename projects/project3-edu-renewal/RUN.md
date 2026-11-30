# 怎么跑（3 步）

## 第 1 步：装东西

Windows（CMD 里跑）：

```
pip install -r requirements.txt
```

Linux / Mac：

```
python3 -m pip install -r requirements.txt
```

装不上就换阿里云的源：`pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/`

## 第 2 步：建库、生成续费任务、跑测试

Windows 和 Linux 一样（`python` 打不开就换 `python3`）：

```
python build_data.py
python renewal.py
python test_acceptance.py
```

测试要显示“14 通过，0 失败”，才算做完。

## 第 3 步：打开看板

```
streamlit run app.py
```

打开浏览器看 http://localhost:8501 ，能看到 15 人、3 人快到期、5 条任务、92%（示例）。

注意：到期日是按“今天 + 相对天数”生成的，不管哪天跑，数字都一样；
看板里每问一次，问题真的会写进 consultations 表。
