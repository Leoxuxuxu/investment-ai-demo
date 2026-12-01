import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from src.practice_cashflow_lookup import CashflowQuery


CONFIG_DIR = Path(__file__).resolve().parents[1] / "config" / "cashflow"


class Clarification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["needs_clarification"]


response_contract = TypeAdapter(CashflowQuery | Clarification)


def main():
    config = json.loads((CONFIG_DIR / "model_v1.json").read_text(encoding="utf-8"))
    prompt = (CONFIG_DIR / config["prompt_file"]).read_text(encoding="utf-8")
    if not prompt.strip():
        raise ValueError("提示词文件为空")

    print(config["prompt_id"], config["config_id"], config["model"])

    query = {
        "client_id": "C01",
        "account_id": "A01",
        "month": "2026-07",
        "metric": "net_cashflow",
        "currency": "CNY",
    }
    cases = [
        ("完整查询", query, "可查询"),
        ("月份不清楚", {"status": "needs_clarification"}, "需澄清"),
        ("夹带估计金额", {**query, "amount": 999}, "拒绝"),
    ]

    for name, mock_output, expected in cases:
        try:
            parsed = response_contract.validate_json(json.dumps(mock_output))
        except ValidationError:
            actual = "拒绝"
        else:
            actual = "需澄清" if isinstance(parsed, Clarification) else "可查询"

        print(f"{name} → {actual}")
        assert actual == expected, f"{name}：预期 {expected}，实际 {actual}"


if __name__ == "__main__":
    main()