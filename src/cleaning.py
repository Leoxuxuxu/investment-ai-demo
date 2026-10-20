from decimal import Decimal, InvalidOperation
from datetime import date

def clean_cashflows(records):
    clean = []
    errors = []
    seen = set()  # 保存已经出现过的完整记录键

    for row_number, record in enumerate(records, start=1):
        client_id = record.get("client_id", "").strip()
        account_id = record.get("account_id", "").strip()
        raw_date = record.get("date", "").strip()
        raw_amount = record.get("amount", "").strip()

        # 1. 检查金额
        if raw_amount == "":
            errors.append({
                "row": row_number,
                "record": record,
                "reason": "金额为空",
            })
            continue  # 跳过当前记录，处理下一条

        try:
            # 临时故障：错误地把负金额转为正金额。
            amount = Decimal(raw_amount)
        except InvalidOperation:
            errors.append({
                "row": row_number,
                "record": record,
                "reason": "金额不是有效数字",
            })
            continue

        if not amount.is_finite():
            errors.append({
                "row": row_number,
                "record": record,
                "reason": "金额不能是 NaN 或无穷大",
            })
            continue

        # 2. 检查日期
        try:
            cashflow_date = date.fromisoformat(raw_date)
        except ValueError:
            errors.append({
                "row": row_number,
                "record": record,
                "reason": "日期无效",
            })
            continue

        # 3. 检查重复
        key = (client_id, account_id, cashflow_date, amount)

        if key in seen:
            errors.append({
                "row": row_number,
                "record": record,
                "reason": "重复记录",
            })
            continue

        seen.add(key)

        # 4. 保存正常记录
        clean.append({
            "client_id": client_id,
            "account_id": account_id,
            "date": cashflow_date,
            "amount": amount,
        })

    return clean, errors
