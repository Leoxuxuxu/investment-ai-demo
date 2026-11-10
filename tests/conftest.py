import pytest

from src.app import app
from src.api.routes import get_current_user

from sqlalchemy import create_engine
from src.repositories import upload_batches


@pytest.fixture
def authenticated_user_a():
    previous = app.dependency_overrides.copy()

    app.dependency_overrides[get_current_user] = (
        lambda: {"username": "user_a"}
    )

    try:
        yield
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


@pytest.fixture(autouse=True)
def isolated_batch_db(tmp_path, monkeypatch):
    """所有测试的上传批次使用独立临时数据库。"""
    db_path = tmp_path / "upload_batches.db"

    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    monkeypatch.setattr(
        upload_batches, "engine", test_engine
    )
    upload_batches.create_batch_table()

    try:
        yield test_engine
    finally:
        test_engine.dispose()