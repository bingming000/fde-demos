"""
Demo 1 校验器 — 按 validation-rules.md 实现
作用：以后再录入 / 导入订单时，先过这一关，不合格就不入库。
历史数据不走这条严格通道，见 build_clean_data.py 的说明：
历史缺失不能编造，只能打旗标、进“未知”桶；新数据才严格拦截。
"""
import re
from datetime import date

ALLOWED_STATUS = {"已完成", "已退货", "已取消", "待发货"}
ALLOWED_PRODUCTS = {"空调", "冰箱", "洗衣机", "电视", "热水器", "风扇"}
ALLOWED_PAYMENT_METHODS = {"微信", "支付宝", "银行卡", "现金", "赊账", "月结"}
ALLOWED_PAYMENT_STATUS = {"未付款", "已付款", "赊账待收"}

# 状态机：只允许这些流转，终态不能再变
ALLOWED_TRANSITIONS = {
    "待发货": {"已完成", "已取消", "已退货"},
    "已完成": {"已退货"},
    "已取消": set(),
    "已退货": set(),
}


def today_str() -> str:
    return date.today().isoformat()


def clean_customer_name(name: str) -> str:
    """去掉导入脏后缀：罗丹_7 -> 罗丹，郑浩_21 -> 郑浩。"""
    return re.sub(r"_\d+$", "", (name or "").strip())


def can_transition(from_status: str, to_status: str) -> bool:
    return to_status in ALLOWED_TRANSITIONS.get(from_status, set())


def validate_customer(row: dict) -> list[str]:
    """校验客户行，返回错误列表（空 = 通过）。"""
    errors = []
    if not (row.get("customer_id") or "").strip():
        errors.append("customer_id 为空")
    if not (row.get("customer_name") or "").strip():
        errors.append("customer_name 为空")
    if not (row.get("region") or "").strip():
        errors.append("region 为空")
    email = (row.get("email") or "").strip()
    phone = (row.get("phone") or "").strip()
    if not email and not phone:
        errors.append("email 和 phone 全空，完全联系不上")
    return errors


def validate_order(row: dict, existing_ids: set | None = None,
                   *, auto_fill_date: bool = True) -> tuple[dict, list[str]]:
    """
    校验一条新订单，返回 (清洗后的行, 错误列表)。
    关键点：
    - total_amount 永远由系统重算，输入的 total_amount 只用来比对，不采信。
    - order_date 为空时系统自动填今天（规则 V-IN-02），不算错误，但要记录。
    - quantity <= 0 直接拦截，退货不要用负数表达（规则 V-ST-03）。
    """
    errors: list[str] = []
    cleaned = dict(row)  # 不改原行
    notes: list[str] = []

    order_id = (row.get("order_id") or "").strip()
    if not order_id:
        errors.append("order_id 为空")
    elif existing_ids is not None and order_id in existing_ids:
        errors.append(f"order_id {order_id} 已存在，疑似重复导入")

    if not (row.get("customer_id") or "").strip():
        errors.append("customer_id 为空：必须先选客户，没有就先建客户")

    # 日期：空就自动填今天；填了但晚于今天就报错
    order_date = (row.get("order_date") or "").strip()
    if not order_date:
        if auto_fill_date:
            cleaned["order_date"] = today_str()
            notes.append(f"order_date 为空，已自动填 {cleaned['order_date']}")
        else:
            errors.append("order_date 为空")
    elif order_date > today_str():
        errors.append(f"order_date {order_date} 晚于今天 {today_str()}")

    product = (row.get("product") or "").strip()
    if product not in ALLOWED_PRODUCTS:
        errors.append(f"product {product!r} 不在允许值里")

    status = (row.get("status") or "").strip()
    if status not in ALLOWED_STATUS:
        errors.append(f"status {status!r} 不在允许值里")

    # 数量 / 单价
    try:
        qty = int(row.get("quantity"))
    except (TypeError, ValueError):
        errors.append(f"quantity {row.get('quantity')!r} 不是整数")
        qty = None
    if qty is not None and qty <= 0:
        errors.append(f"quantity 为 {qty}，必须 > 0；退货请走状态变更，不要用负数")

    try:
        price = int(row.get("unit_price"))
    except (TypeError, ValueError):
        errors.append(f"unit_price {row.get('unit_price')!r} 不是整数")
        price = None
    if price is not None and price <= 0:
        errors.append(f"unit_price 为 {price}，必须 > 0")

    # 金额：永远重算
    if qty is not None and price is not None:
        correct_total = qty * price
        try:
            given_total = int(row.get("total_amount"))
        except (TypeError, ValueError):
            given_total = None
        if given_total is not None and given_total != correct_total:
            notes.append(f"total_amount 由 {given_total} 纠正为 {correct_total}")
        cleaned["total_amount"] = str(correct_total)

    # 付款：方式和状态分开；已完成必须已付款（赊账除外）
    payment_method = (row.get("payment_method") or "").strip()
    if not payment_method:
        errors.append("payment_method 为空：赊账 / 月结也要选，不能空着")
    elif payment_method not in ALLOWED_PAYMENT_METHODS:
        errors.append(f"payment_method {payment_method!r} 不在允许值里")

    payment_status = (row.get("payment_status") or "").strip()
    if status == "已完成":
        if payment_method in {"赊账", "月结"}:
            if payment_status not in {"赊账待收", "已付款"}:
                errors.append("已完成 + 赊账/月结时，payment_status 必须是“赊账待收”或“已付款”")
        elif payment_status not in {"", "已付款"}:
            # 历史行没有 payment_status 列时，payment_method 非空即视为已付款，不额外报错
            errors.append("已完成时 payment_status 必须是“已付款”")
        if not payment_method:
            errors.append("已完成但缺付款方式：状态流转被拦截")

    if notes:
        cleaned["_notes"] = "; ".join(notes)
    return cleaned, errors


def validate_import_row(row: dict, existing_ids: set) -> tuple[dict | None, str | None]:
    """
    导入时用：通过返回 (清洗后的行, None)，
    不通过返回 (None, 隔离原因)，该行进隔离区，不入库。
    """
    cleaned, errors = validate_order(row, existing_ids, auto_fill_date=False)
    if errors:
        return None, "; ".join(errors)
    return cleaned, None
