import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.repositories.database import (
    Account,
    Base,
    Client,
    enable_foreign_keys,
)
from src.services.account_import import import_accounts


@pytest.fixture
def db_engine(tmp_path):
    """每项测试独立的临时SQLite文件，不使用原始练习库。"""
    path = tmp_path / "test_import.db"
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    event.listen(engine, "connect", enable_foreign_keys)
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            session.add_all([
                Client(client_id="C01", client_name="模拟客户一"),
                Client(client_id="C02", client_name="模拟客户二"),
            ])
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def normal_records():
    return [
        {
            "account_id": f"A{number}",
            "client_id": "C01" if number % 2 else "C02",
            "account_name": f"模拟账户{number}",
        }
        for number in range(11, 16)
    ]


def account_snapshot(engine):
    """同时比较行数和具体内容，避免仅行数相同却数据被改动。"""
    with Session(engine) as session:
        rows = session.execute(
            select(Account.account_id, Account.client_id, Account.account_name)
            .order_by(Account.account_id)
        ).all()
        return [tuple(row) for row in rows]


def test_normal_batch_commits(db_engine, normal_records):
    assert account_snapshot(db_engine) == []
    assert import_accounts(db_engine, normal_records) == 5
    assert account_snapshot(db_engine) == [
        (row["account_id"], row["client_id"], row["account_name"])
        for row in normal_records
    ]


def test_third_invalid_record_rolls_back_all(db_engine, normal_records):
    normal_records[2]["client_id"] = "C99"
    before = account_snapshot(db_engine)
    with pytest.raises(IntegrityError):
        import_accounts(db_engine, normal_records)
    # 前两条已经flush，也必须一起撤销。
    assert account_snapshot(db_engine) == before == []


def test_failed_batch_preserves_existing_rows(db_engine, normal_records):
    import_accounts(db_engine, [
        {"account_id": "A01", "client_id": "C01", "account_name": "原有账户"}
    ])
    before = account_snapshot(db_engine)
    normal_records[2]["client_id"] = "C99"
    with pytest.raises(IntegrityError):
        import_accounts(db_engine, normal_records)
    assert account_snapshot(db_engine) == before


def test_repeat_batch_inserts_nothing(db_engine, normal_records):
    assert import_accounts(db_engine, normal_records) == 5
    before = account_snapshot(db_engine)
    assert import_accounts(db_engine, normal_records) == 0
    assert account_snapshot(db_engine) == before


def test_duplicate_in_same_batch_is_skipped(db_engine, normal_records):
    records = normal_records + [normal_records[0].copy()]
    assert import_accounts(db_engine, records) == 5
    assert len(account_snapshot(db_engine)) == 5


def test_conflicting_existing_account_rolls_back_new_row(db_engine, normal_records):
    import_accounts(db_engine, [normal_records[0]])
    before = account_snapshot(db_engine)
    conflicting = normal_records[0] | {"client_id": "C02"}
    with pytest.raises(ValueError, match="已存在"):
        import_accounts(db_engine, [normal_records[1], conflicting])
    assert account_snapshot(db_engine) == before


def test_conflict_inside_batch_rolls_back(db_engine, normal_records):
    conflicting = normal_records[0] | {"account_name": "不同名称"}
    with pytest.raises(ValueError, match="已存在"):
        import_accounts(db_engine, [normal_records[0], conflicting])
    assert account_snapshot(db_engine) == []


def test_empty_batch_changes_nothing(db_engine):
    assert import_accounts(db_engine, []) == 0
    assert account_snapshot(db_engine) == []


def test_corrected_batch_can_retry(db_engine, normal_records):
    invalid = [row.copy() for row in normal_records]
    invalid[2]["client_id"] = "C99"
    with pytest.raises(IntegrityError):
        import_accounts(db_engine, invalid)
    assert import_accounts(db_engine, normal_records) == 5
    assert len(account_snapshot(db_engine)) == 5
