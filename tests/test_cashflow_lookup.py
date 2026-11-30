from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.practice_cashflow_lookup import SOURCE, CashflowQuery, lookup_cashflow


def query_fields(client_id="C01", account_id="A01", month="2026-07"):
    return {
        "client_id": client_id,
        "account_id": account_id,
        "month": month,
        "metric": "net_cashflow",
        "currency": "CNY",
    }


@pytest.mark.parametrize(
    "client_id, account_id, month, expected_total, expected_ids",
    [
        ("C01", "A01", "2026-07", "80.25", ["CF01", "CF02"]),
        ("C01", "A01", "2026-08", "10.00", ["CF03"]),
        ("C02", "A02", "2026-07", "-50.00", ["CF04"]),
    ],
    ids=["july-month-end", "august-first-day", "negative-outflow"],
)
def test_net_cashflow_matches_hand_calculation(
    client_id, account_id, month, expected_total, expected_ids
):
    query = CashflowQuery.model_validate(query_fields(client_id, account_id, month))
    result = lookup_cashflow(query, SOURCE)

    assert result["status"] == "ok"
    assert isinstance(result["net_cashflow"], Decimal)
    assert result["net_cashflow"] == Decimal(expected_total)
    assert [row["source_id"] for row in result["evidence"]] == expected_ids


@pytest.mark.parametrize("field", ["amount", "balance"])
def test_model_cannot_supply_financial_values(field):
    fields = query_fields()
    fields[field] = "999"

    with pytest.raises(ValidationError) as exc_info:
        CashflowQuery.model_validate(fields)

    assert any(
        error["loc"] == (field,) and error["type"] == "extra_forbidden"
        for error in exc_info.value.errors()
    )


def test_ending_balance_is_unsupported():
    fields = query_fields()
    fields["metric"] = "ending_balance"

    with pytest.raises(ValidationError) as exc_info:
        CashflowQuery.model_validate(fields)

    assert any(error["loc"] == ("metric",) for error in exc_info.value.errors())


def test_no_records_returns_no_data():
    query = CashflowQuery.model_validate(query_fields(month="2026-09"))
    result = lookup_cashflow(query, SOURCE)

    assert result["status"] == "no_data"
    assert result["net_cashflow"] is None
    assert result["evidence"] == []