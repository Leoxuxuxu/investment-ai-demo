from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from src.app import app


@pytest.fixture
def client(authenticated_user_a):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def valid_payload():
    return {
        "client_id": "C01",
        "account_id": "A01",
        "date": "2026-07-01",
        "amount": "100.50",
    }


@pytest.mark.parametrize(
    "changes, removed_field, expected_location, expected_type",
    [
        pytest.param(
            {"client_id": ""},
            None,
            "body.client_id",
            "string_pattern_mismatch",
            id="empty-client-id",
        ),
        pytest.param(
            {"date": "2026-02-30"},
            None,
            "body.date",
            None,
            id="invalid-date",
        ),
        pytest.param(
            {"amount": "abc"},
            None,
            "body.amount",
            "decimal_parsing",
            id="non-numeric-amount",
        ),
        pytest.param(
            {},
            "amount",
            "body.amount",
            "missing",
            id="missing-amount",
        ),
        pytest.param(
            {"unexpected": "test"},
            None,
            "body.unexpected",
            "extra_forbidden",
            id="extra-field",
        ),
    ],
)
def test_invalid_cashflow(
    client,
    valid_payload,
    changes,
    removed_field,
    expected_location,
    expected_type,
):
    """坏输入必须被拒绝，并指明有问题的字段。"""
    payload = valid_payload.copy()
    payload.update(changes)

    if removed_field is not None:
        payload.pop(removed_field)

    response = client.post("/cashflows", json=payload)

    assert response.status_code == 422

    body = response.json()

    # 检查统一错误结构及可读提示。
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == "输入格式有误，请检查指定字段"

    # 响应体与响应头应使用相同请求编号。
    assert isinstance(body["request_id"], str)
    assert body["request_id"]
    assert body["request_id"] == response.headers["X-Request-ID"]

    errors = body["details"]
    assert isinstance(errors, list)

    matching_errors = [
        error
        for error in errors
        if error["field"] == expected_location
    ]

    assert matching_errors, errors

    # 日期错误的具体类型可能随验证库版本变化，
    # 因此该场景只核对状态码和字段位置。
    if expected_type is not None:
        assert any(
            error["type"] == expected_type
            for error in matching_errors
        )


@pytest.mark.parametrize(
    "amount",
    ["100.50", "-100.50", "0"],
    ids=["positive", "negative", "zero"],
)
def test_valid_amount(client, valid_payload, amount):
    """防止把合法负现金流或零金额机械拒绝。"""
    valid_payload["amount"] = amount

    response = client.post(
        "/cashflows",
        json=valid_payload,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["client_id"] == "C01"
    assert data["account_id"] == "A01"
    assert data["date"] == "2026-07-01"
    assert Decimal(str(data["amount"])) == Decimal(amount)