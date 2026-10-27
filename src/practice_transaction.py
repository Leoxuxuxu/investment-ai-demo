from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.repositories.database import (
    Account,
    Base,
    Client,
    enable_foreign_keys,
)
from src.services.account_import import import_accounts


def count_accounts(engine):
    with Session(engine) as session:
        return session.scalar(
            select(func.count()).select_from(Account)
        )


def main():
    normal_records = [
        {"account_id": "A11", "client_id": "C01", "account_name": "模拟账户11"},
        {"account_id": "A12", "client_id": "C02", "account_name": "模拟账户12"},
        {"account_id": "A13", "client_id": "C01", "account_name": "模拟账户13"},
        {"account_id": "A14", "client_id": "C02", "account_name": "模拟账户14"},
        {"account_id": "A15", "client_id": "C01", "account_name": "模拟账户15"},
    ]

    invalid_records = [
        record.copy() for record in normal_records
    ]
    invalid_records[2]["client_id"] = "C99"

    with TemporaryDirectory(prefix="transaction-practice-") as folder:
        db_path = Path(folder) / "practice.db"
        engine = create_engine(
            f"sqlite:///{db_path.as_posix()}"
        )
        event.listen(
            engine,
            "connect",
            enable_foreign_keys,
        )

        try:
            Base.metadata.create_all(engine)

            # 先准备外键需要引用的客户。
            with Session(engine) as session, session.begin():
                session.add_all([
                    Client(client_id="C01", client_name="模拟客户一"),
                    Client(client_id="C02", client_name="模拟客户二"),
                ])

            print("初始账户数：", count_accounts(engine))

            # 先测试异常批次，避免正常批次的主键影响测试。
            try:
                import_accounts(engine, invalid_records)
            except IntegrityError as exc:
                print("异常批次被拒绝：", exc.orig)
            else:
                raise AssertionError("异常批次不应该成功")

            after_failure = count_accounts(engine)
            print("回滚后账户数：", after_failure)
            assert after_failure == 0

            # 再测试正常批次。
            inserted = import_accounts(
                engine,
                normal_records,
            )

            after_success = count_accounts(engine)
            print("正常批次导入条数：", inserted)
            print("提交后账户数：", after_success)

            assert inserted == 5
            assert after_success == 5

        finally:
            # Windows下释放连接，确保临时数据库可以删除。
            engine.dispose()


if __name__ == "__main__":
    main()