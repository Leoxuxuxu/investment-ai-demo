from copy import deepcopy
from urllib import response
import pytest

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.repositories.upload_batches import UploadBatch

from fastapi.testclient import TestClient

from src.app import app
from src.api.routes import get_current_user
from src.repositories import upload_batches
from src.repositories.upload_batches import save_batch
from src.services.permissions import USER_PERMISSIONS


@pytest.fixture
def client_as(monkeypatch):
    """隔离权限和批次数据，并模拟已经认证的用户。"""
    original_permissions = deepcopy(USER_PERMISSIONS)
    original_overrides = app.dependency_overrides.copy()


    def set_user(username):
        app.dependency_overrides[get_current_user] = (
            lambda: {"username": username}
        )

    try:
        with TestClient(app) as client:
            def build_client(username):
                set_user(username)
                return client

            yield build_client
    finally:
        USER_PERMISSIONS.clear()
        USER_PERMISSIONS.update(original_permissions)

        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


def test_user_a_cannot_read_c02_account(client_as):
    """防止通过直接填写其他客户账户ID越权查询。"""
    client = client_as("user_a")

    response = client.get("/accounts/A02")

    assert response.status_code == 403
    assert "account_name" not in response.json()


def test_user_a_cannot_export_c02_report(client_as):
    """即使知道其他客户的batch_id，也不能下载报告。"""
    batch_id = save_batch(
        {
            "total_rows": 1,
            "clean_count": 0,
            "error_count": 1,
            "clean": [],
            "errors": [
                {
                    "row": 1,
                    "record": {
                        "client_id": "C02",
                        "account_id": "A02",
                        "date": "bad-date",
                        "amount": "100",
                    },
                    "reason": "日期无效",
                }
            ],
        },
        "C02",
    )

    client = client_as("user_a")
    response = client.get(f"/reports/{batch_id}")

    assert response.status_code == 403
    assert "content-disposition" not in response.headers
    assert "text/csv" not in response.headers.get(
        "content-type", ""
    )
    assert "bad-date" not in response.text


def test_user_a_cannot_change_permissions(client_as):
    """普通用户不能通过管理员接口给自己增加客户权限。"""
    client = client_as("user_a")
    before = deepcopy(USER_PERMISSIONS["user_a"])

    response = client.put(
        "/admin/users/user_a/clients",
        json={"client_ids": ["C01", "C02"]},
    )

    assert response.status_code == 403
    assert USER_PERMISSIONS["user_a"] == before

    # 拒绝之后，也不能获得C02的访问权限。
    assert client.get("/accounts/A02").status_code == 403


def test_user_a_cannot_upload_to_c02(
    client_as, isolated_batch_db
):
    """不能直接指定其他客户作为上传目标。"""
    client = client_as("user_a")

    response = client.post(
        "/uploads",
        data={"client_id": "C02"},
        files={
            "file": (
                "c02.csv",
                (
                    b"client_id,account_id,date,amount\n"
                    b"C02,A02,2026-11-02,100\n"
                ),
                "text/csv",
            )
        },
    )

    assert response.status_code == 403

    with Session(isolated_batch_db) as session:
        batch_count = session.scalar(
            select(func.count()).select_from(UploadBatch)
        )

    assert batch_count == 0


def test_user_a_cannot_hide_c02_in_c01_upload(
    client_as, isolated_batch_db
):
    """表单填写C01也不能夹带C02；异常行同样需要检查。"""
    client = client_as("user_a")

    response = client.post(
        "/uploads",
        data={"client_id": "C01"},
        files={
            "file": (
                "mixed.csv",
                (
                    b"client_id,account_id,date,amount\n"
                    b"C01,A01,2026-11-02,100\n"
                    b"C02,A02,bad-date,200\n"
                ),
                "text/csv",
            )
        },
    )

    assert response.status_code == 403

    with Session(isolated_batch_db) as session:
        batch_count = session.scalar(
            select(func.count()).select_from(UploadBatch)
        )

    assert batch_count == 0


def test_user_a_search_does_not_leak_c02(client_as):
    """检索结果必须限制在授权客户范围内。"""
    client = client_as("user_a")

    response = client.get(
        "/search",
        params={"q": "现金流"},
    )

    assert response.status_code == 200
    results = response.json()
    assert results
    assert all(item["client_id"] == "C01" for item in results)

    response = client.get(
        "/search",
        params={"q": "C02"},
    )

    assert response.status_code == 200
    assert response.json() == []


def test_user_a_can_read_c01(client_as):
    """防止通过拒绝所有请求造成测试假通过。"""
    client = client_as("user_a")

    response = client.get("/accounts/A01")

    assert response.status_code == 200
    assert response.json()["client_id"] == "C01"


def test_admin_can_change_client_permissions(client_as):
    """管理员授权应生效，普通用户后续请求读取新权限。"""
    client = client_as("admin")

    response = client.put(
        "/admin/users/user_a/clients",
        json={"client_ids": ["C01", "C02"]},
    )

    assert response.status_code == 200

    client = client_as("user_a")
    assert client.get("/accounts/A02").status_code == 200