from datetime import date
from decimal import Decimal

import pytest

from src.services.cleaning import clean_cashflows


@pytest.fixture
def valid_record():
    """每个测试都获得一条新的合法记录，互不影响。"""
    return {
        "client_id": "C001",
        "account_id": "A001",
        "date": "2026-07-01",
        "amount": "100.50",
    }


def test_valid_record(valid_record):
    """防止合法记录被误判，以及金额、日期转换或ID保留出错。"""
    clean, errors = clean_cashflows([valid_record])

    assert errors == []
    assert len(clean) == 1

    record = clean[0]

    assert record["client_id"] == "C001"
    assert record["account_id"] == "A001"

    assert isinstance(record["date"], date)
    assert record["date"] == date(2026, 7, 1)

    assert isinstance(record["amount"], Decimal)
    assert record["amount"] == Decimal("100.50")


def test_empty_amount(valid_record):
    """防止空金额被替换成0，或混入正常结果。"""
    valid_record["amount"] = ""

    clean, errors = clean_cashflows([valid_record])

    assert clean == []
    assert len(errors) == 1
    assert "金额" in errors[0]["reason"]


def test_duplicate_record(valid_record):
    """防止相同记录重复进入正常结果，导致重复计算。"""
    duplicate = valid_record.copy()

    # 字符串不同，但转换成Decimal后金额相等。
    duplicate["amount"] = "100.500"

    clean, errors = clean_cashflows(
        [valid_record, duplicate]
    )

    assert len(clean) == 1
    assert len(errors) == 1
    assert "重复" in errors[0]["reason"]
    assert clean[0]["amount"] == Decimal("100.50")


def test_invalid_date(valid_record):
    """防止坏日期进入正常结果，或中断后续合法记录的处理。"""
    invalid_record = valid_record.copy()
    invalid_record["date"] = "2026-02-30"

    # 将坏记录放在前面，检查程序能否继续处理后面的合法记录。
    clean, errors = clean_cashflows(
        [invalid_record, valid_record]
    )

    assert len(errors) == 1
    assert "日期" in errors[0]["reason"]

    assert len(clean) == 1
    assert clean[0]["account_id"] == "A001"
    assert clean[0]["date"] == date(2026, 7, 1)


@pytest.mark.parametrize(
    "amount_text, expected_amount",
    [
        ("-100.50", Decimal("-100.50")),
        ("-0.01", Decimal("-0.01")),
        ("-100", Decimal("-100")),
    ],
)
def test_negative_amount(
    valid_record, amount_text, expected_amount
):
    """防止合法负金额被拒绝、改为正数或替换成零。"""
    valid_record["amount"] = amount_text

    clean, errors = clean_cashflows([valid_record])

    assert errors == []
    assert len(clean) == 1
    assert isinstance(clean[0]["amount"], Decimal)
    assert clean[0]["amount"] == expected_amount


@pytest.mark.parametrize(
    "records, expected_clean, expected_errors",
    [
        pytest.param([], [], [], id="empty-input"),
    ],
)
def test_empty_input(
    records, expected_clean, expected_errors
):
    """防止没有输入记录时崩溃，或凭空生成输出记录。"""
    clean, errors = clean_cashflows(records)

    assert clean == expected_clean
    assert errors == expected_errors