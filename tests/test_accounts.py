import pytest
from fastapi.testclient import TestClient

from src.app import app
from src.repositories.accounts import get_accounts_source
from src.services.accounts import AccountNotFoundError, get_account


@pytest.fixture
def sample_accounts():
    return {
        "A01": {"account_id": "A01", "client_id": "C01", "account_name": "测试账户"}
    }


def test_get_account_directly(sample_accounts):
    """直接传字典检查业务逻辑，不需要HTTP客户端。"""
    account = get_account("A01", sample_accounts)
    assert account == sample_accounts["A01"]
    account["account_name"] = "修改返回值"
    assert sample_accounts["A01"]["account_name"] == "测试账户"


@pytest.mark.parametrize("accounts", [{}, {"A02": {"account_id": "A02"}}])
def test_missing_account_directly(accounts):
    """普通业务异常不依赖HTTP状态码。"""
    with pytest.raises(AccountNotFoundError, match="账户不存在"):
        get_account("A01", accounts)


def test_switch_data_source(authenticated_user_a):
    """通过FastAPI依赖覆盖切换数据源，并在结束后恢复。"""
    previous = app.dependency_overrides.copy()
    alternate = {
        "A88": {
            "account_id": "A88",
            "client_id": "C01",
            "account_name": "替代数据源",
        }
    }
    try:
        app.dependency_overrides[get_accounts_source] = lambda: alternate
        with TestClient(app) as client:
            response = client.get("/accounts/A88")
            assert response.status_code == 200
            assert response.json() == alternate["A88"]
            missing = client.get("/accounts/A01")
            assert missing.status_code == 404
            assert missing.json()["code"] == "NOT_FOUND"
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
