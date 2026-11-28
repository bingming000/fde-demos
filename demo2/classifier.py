"""
Demo 2 分类器（模拟版，不用 Key 就能跑）
作用：把一条微信报修文字拆成 设备 / 故障 / 位置 / 紧急程度。

为什么先做模拟版：
- 没 Key 也能把全流程跑通：提取 -> 生成工单 -> 派单 -> 评估。
- 接口和真 LLM 版一样：输入 text，输出一个 dict。
  以后有 Key 了，把 classify() 换成调 LLM（见 prompt.md），
  其他代码（建库、评估、看板）不用改。

规则说明（关键词，按顺序判断，顺序就是优先级）：
- 故障先判“安全类”（漏电/冒烟），再判制冷、漏水、异响、开机、显示，
  最后都对不上才归“其他”。顺序错了，R001 这种双故障单就会判错。
- 紧急程度：安全类直接紧急；冰箱不制冷、老人冻着、漏水淹了也紧急；
  其他按故障类型给一般 / 低。
- 位置：只认文中明确提到的楼层 / 房间，没提就填“未知”，不许猜。
- 置信度：设备 + 故障 + 位置都找到了 = 高；缺一项 = 中；设备未知 = 低，进复核。
"""
import re

DEVICES = ["空调", "冰箱", "洗衣机", "电视", "热水器", "风扇"]

DISPATCH = {
    "空调": "制冷组（张师傅）",
    "冰箱": "制冷组（张师傅）",
    "洗衣机": "家电组（李师傅）",
    "热水器": "家电组（李师傅）",
    "电视": "电器组（王师傅）",
    "风扇": "电器组（王师傅）",
    "未知": "不自动派单，进复核",
}

LOCATION_PATTERNS = [
    r"[一二三四五]楼大厅", r"[一二三四五]楼办公室", r"[一二三四五]楼",
    r"一楼大厅", r"一楼", r"大厅", r"办公室", r"卧室", r"厨房",
]


def _extract_device(text: str) -> str:
    for d in DEVICES:
        if d in text:
            return d
    return "未知"


def _extract_fault(text: str) -> str:
    # 顺序很重要：安全类最先，其次制冷，再是其他
    if any(k in text for k in ["漏电", "麻手", "跳闸", "断电"]):
        return "漏电/跳闸"
    if any(k in text for k in ["冒烟", "烧焦"]):
        return "异味/冒烟"
    if any(k in text for k in ["不制冷", "不凉", "不制热", "不热", "不出热水"]):
        # “不出热水”在 R008 里其实是显示异常，但文本里有 E1，放到显示异常前面处理
        if "E1" in text or "报错" in text:
            return "显示异常"
        return "不制冷/不制热"
    if "漏水" in text or "滴到" in text:
        return "漏水"
    if any(k in text for k in ["嗡嗡", "声音大", "吵", "响", "抖"]):
        return "异响/噪音"
    if any(k in text for k in ["黑屏", "开不了机", "花屏", "颜色不对"]):
        # 花屏是显示问题，不是开不了机
        if any(k in text for k in ["花屏", "颜色不对"]):
            return "显示异常"
        return "无法开机"
    if "E1" in text or "报错" in text:
        return "显示异常"
    return "其他"


def _extract_location(text: str) -> str:
    for pat in LOCATION_PATTERNS:
        m = re.search(pat, text)
        if m:
            return m.group(0)
    return "未知"


def _urgency(text: str, device: str, fault: str) -> str:
    if fault in ("漏电/跳闸", "异味/冒烟"):
        return "紧急"
    if any(k in text for k in ["臭了", "淹", "泡", "滴到楼下", "老人", "冻得"]):
        return "紧急"
    if device == "冰箱" and fault == "不制冷/不制热":
        return "紧急"
    if fault in ("无法开机", "不制冷/不制热", "漏水", "异响/噪音", "显示异常"):
        return "一般"
    return "低"


def classify(text: str) -> dict:
    """输入一条报修文字，输出提取结果。真 LLM 版保持同样的输出格式。"""
    device = _extract_device(text)
    fault = _extract_fault(text)
    location = _extract_location(text)
    urgency = _urgency(text, device, fault)

    found = sum([device != "未知", fault != "其他", location != "未知"])
    if device == "未知":
        confidence = "低"
    elif found == 3:
        confidence = "高"
    else:
        confidence = "中"

    return {
        "device": device,
        "fault": fault,
        "location": location,
        "urgency": urgency,
        "confidence": confidence,
        "dispatch": DISPATCH[device],
        "needs_review": confidence == "低" or urgency == "紧急" and device == "未知",
    }
