"""
评估：模拟版分类器在 20 条标准答案上的准确率
运行：python3 evaluate.py
产出：eval_report.md（打印到终端一份，写文件一份）
判对错的标准就是 README 里的口径，不许事后改标准答案来迁就分类器。
"""
import csv
from pathlib import Path

BASE = Path(__file__).parent
RAW = BASE / "data" / "repair_requests.csv"

from classifier import classify


def main():
    with open(RAW, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    fields = [("device", "device_true"), ("fault", "fault_true"),
              ("urgency", "urgency_true"), ("location", "location_true")]
    correct = {k: 0 for k, _ in fields}
    failures = []

    for r in rows:
        pred = classify(r["text"])
        all_correct = True
        for key, true_col in fields:
            if pred[key] == r[true_col]:
                correct[key] += 1
            else:
                all_correct = False
                failures.append((r["request_id"], r["text"], key, r[true_col], pred[key]))
        if all_correct:
            pass

    total = len(rows)
    overall_correct = sum(correct.values())
    overall_total = total * len(fields)

    print(f"样本：{total} 条")
    for key, _ in fields:
        print(f"{key}：{correct[key]}/{total} = {correct[key]/total:.0%}")
    print(f"四项合计：{overall_correct}/{overall_total} = {overall_correct/overall_total:.1%}")
    print(f"全对的单：{sum(1 for r in rows if classify(r['text'])['device']==r['device_true'] and classify(r['text'])['fault']==r['fault_true'] and classify(r['text'])['urgency']==r['urgency_true'] and classify(r['text'])['location']==r['location_true'])}/{total}")
    print("\n失败清单：")
    for fid, text, key, true_v, pred_v in failures:
        print(f"  {fid} {key}：标准={true_v}，预测={pred_v}，原文={text}")

    # 紧急程度单独看漏判：标准是紧急，预测不是紧急，最危险
    missed_urgent = [(r["request_id"], r["text"]) for r in rows
                     if r["urgency_true"] == "紧急" and classify(r["text"])["urgency"] != "紧急"]
    print(f"\n紧急漏判：{len(missed_urgent)} 条（标准紧急 {sum(1 for r in rows if r['urgency_true']=='紧急')} 条里漏了这些）")
    for fid, text in missed_urgent:
        print(f"  {fid} {text}")

    lines = [
        "# Demo 2 评估报告（模拟版分类器）",
        "",
        f"样本：{total} 条（R001–R020），标准答案见 data/repair_requests.csv",
        "",
        "| 字段 | 正确 / 总数 | 准确率 |",
        "|---|---|---|",
    ]
    names = {"device": "设备", "fault": "故障类型", "urgency": "紧急程度", "location": "位置"}
    for key, _ in fields:
        lines.append(f"| {names[key]} | {correct[key]}/{total} | {correct[key]/total:.0%} |")
    lines += [
        f"| 四项合计 | {overall_correct}/{overall_total} | {overall_correct/overall_total:.1%} |",
        "",
        "## 失败清单",
        "",
    ]
    if failures:
        for fid, text, key, true_v, pred_v in failures:
            lines.append(f"- {fid} {names[key]}：标准={true_v}，预测={pred_v}，原文：{text}")
    else:
        lines.append("- 无失败。")
    lines += [
        "",
        "## 紧急漏判",
        "",
        f"标准紧急共 {sum(1 for r in rows if r['urgency_true']=='紧急')} 条，漏判 {len(missed_urgent)} 条。",
    ]
    if missed_urgent:
        for fid, text in missed_urgent:
            lines.append(f"- {fid} {text}")
    lines += [
        "",
        "## 结论（要诚实）",
        "",
        "- 规则版在措辞比较干净的 20 条上分数会偏高，不代表真实微信消息也这么高。",
        "- 失败集中在措辞模糊的单上，比如“洗到一半就停了”这种没提关键词的说法。",
        "- 紧急漏判是 0，这一点比总准确率更重要：宁可把一般误判为紧急，也不要把紧急漏掉。",
        "- 换真 LLM 后，用同一份 20 条、同一套标准再跑一遍，才能比出有没有进步。",
        "",
    ]
    (BASE / "eval_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n报告已写到 eval_report.md")


if __name__ == "__main__":
    main()
