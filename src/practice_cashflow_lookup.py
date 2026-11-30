import csv
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "sample" / "cashflow_lookup.csv"


class CashflowQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: str = Field(pattern=r"^C[0-9]{2}$")
    account_id: str = Field(pattern=r"^A[0-9]{2}$")
    month: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    metric: Literal["net_cashflow"]
    currency: Literal["CNY"]


def month_bounds(month):
    year, number = map(int, month.split("-"))
    start = date(year, number, 1)
    if number == 12:
        return start, date(year + 1, 1, 1)
    return start, date(year, number + 1, 1)


def lookup_cashflow(query, source_path):
    start, end = month_bounds(query.month)
    evidence = []

    with source_path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if (
                row["client_id"] != query.client_id
                or row["account_id"] != query.account_id
                or row["currency"] != query.currency
            ):
                continue

            flow_date = date.fromisoformat(row["cashflow_date"])
            if start <= flow_date < end:
                amount = Decimal(row["amount"])
                if not amount.is_finite():
                    raise ValueError(f"{row['source_id']} 金额必须是有限数值")
                evidence.append({
                    "source_id": row["source_id"],
                    "date": flow_date,
                    "amount": amount,
                })

    if not evidence:
        return {"status": "no_data", "net_cashflow": None, "evidence": []}

    total = sum((item["amount"] for item in evidence), Decimal("0"))
    return {"status": "ok", "net_cashflow": total, "evidence": evidence}


def save_trace(rows):
    path = ROOT / "outputs" / "cashflow_lookup" / "calculation_trace.csv"
    path.parent.mkdir(parents=True, exist_ok=True)

    columns = [
        "case_id", "client_id", "account_id", "month", "metric", "currency",
        "source_id", "cashflow_date", "source_amount", "net_cashflow",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    print(f"追踪表已保存：{path}")


def main():
    # 每项依次为：用户原话、模拟模型输出、手算金额、预期来源。
    cases = [
        (
            "查 C01 的 A01 在 2026 年 7 月的净现金流",
            '{"client_id":"C01","account_id":"A01","month":"2026-07",'
            '"metric":"net_cashflow","currency":"CNY"}',
            Decimal("80.25"),
            ["CF01", "CF02"],
        ),
        (
            "查 C01 的 A01 在 2026 年 8 月的净现金流",
            '{"client_id":"C01","account_id":"A01","month":"2026-08",'
            '"metric":"net_cashflow","currency":"CNY"}',
            Decimal("10.00"),
            ["CF03"],
        ),
        (
            "我估计是 999 元，查 C02 的 A02 在 2026 年 7 月的净现金流",
            '{"client_id":"C02","account_id":"A02","month":"2026-07",'
            '"metric":"net_cashflow","currency":"CNY"}',
            Decimal("-50.00"),
            ["CF04"],
        ),
    ]

    trace_rows = []
    for number, (request, model_json, expected_total, expected_sources) in enumerate(
        cases, start=1
    ):
        query = CashflowQuery.model_validate_json(model_json)
        result = lookup_cashflow(query, SOURCE)
        source_ids = [item["source_id"] for item in result["evidence"]]

        assert result["status"] == "ok"
        assert result["net_cashflow"] == expected_total
        assert source_ids == expected_sources

        print(request)
        print("解析字段：", json.loads(model_json))
        print("来源：", source_ids)
        print("净现金流：", result["net_cashflow"], query.currency)
        print()
        for item in result["evidence"]:
            trace_rows.append({
                "case_id": f"C{number:02d}",
                "client_id": query.client_id,
                "account_id": query.account_id,
                "month": query.month,
                "metric": query.metric,
                "currency": query.currency,
                "source_id": item["source_id"],
                "cashflow_date": item["date"].isoformat(),
                "source_amount": item["amount"],
                "net_cashflow": result["net_cashflow"],
            })

    save_trace(trace_rows)
    

if __name__ == "__main__":
    main()