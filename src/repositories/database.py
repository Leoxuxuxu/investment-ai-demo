import os

from pathlib import Path

from sqlalchemy import (
    ForeignKey,
    String,
    Text,
    create_engine,
    event,
    func,
    select,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
)


# 当前文件位于 src/repositories/，向上定位项目根目录。
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATABASE_PATH = PROJECT_ROOT / "outputs" / "investment.db"

# 设置了DATABASE_URL就使用它，否则继续使用原来的SQLite。
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    f"sqlite:///{DATABASE_PATH.as_posix()}",
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)


# PRAGMA是SQLite专用指令，不能发送给PostgreSQL。
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


class Base(DeclarativeBase):
    pass


class Client(Base):
    __tablename__ = "clients"

    client_id: Mapped[str] = mapped_column(
        String,
        primary_key=True,
    )

    client_name: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )


class Account(Base):
    __tablename__ = "accounts"

    account_id: Mapped[str] = mapped_column(
        String,
        primary_key=True,
    )

    client_id: Mapped[str] = mapped_column(
        ForeignKey("clients.client_id"),
        nullable=False,
    )

    account_name: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )


class Document(Base):
    __tablename__ = "documents"

    document_id: Mapped[str] = mapped_column(
        String,
        primary_key=True,
    )

    account_id: Mapped[str] = mapped_column(
        ForeignKey("accounts.account_id"),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )


def create_tables():
    if engine.dialect.name == "sqlite":
        DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    Base.metadata.create_all(engine)


def insert_sample_data():
    # 正常结束时提交；发生异常时回滚。
    with Session(engine) as session, session.begin():
        clients = [
            Client(client_id="C01", client_name="模拟客户一"),
            Client(client_id="C02", client_name="模拟客户二"),
        ]

        for client in clients:
            if session.get(Client, client.client_id) is None:
                session.add(client)

        # 先写入客户，确保后续账户引用的客户存在。
        session.flush()

        accounts = [
            Account(
                account_id="A01",
                client_id="C01",
                account_name="模拟账户一",
            ),
            Account(
                account_id="A02",
                client_id="C02",
                account_name="模拟账户二",
            ),
        ]

        for account in accounts:
            if session.get(Account, account.account_id) is None:
                session.add(account)

        session.flush()

        documents = [
            Document(
                document_id="D001",
                account_id="A01",
                title="账户一现金流规则",
                content="模拟规则：现金流日期应填写实际发生日期。",
            ),
            Document(
                document_id="D002",
                account_id="A01",
                title="账户一月度说明",
                content="模拟说明：负现金流可能表示资金流出。",
            ),
            Document(
                document_id="D003",
                account_id="A02",
                title="账户二数据要求",
                content="模拟要求：缺失金额需要人工复核。",
            ),
        ]

        for document in documents:
            if session.get(Document, document.document_id) is None:
                session.add(document)


def show_counts():
    with Session(engine) as session:
        for model in [Client, Account, Document]:
            count = session.scalar(
                select(func.count()).select_from(model)
            )
            print(f"{model.__tablename__}: {count}")


def main():
    create_tables()
    insert_sample_data()
    show_counts()
    print(f"数据库类型：{engine.dialect.name}")

    if engine.dialect.name == "sqlite":
        print(f"数据库位置：{DATABASE_PATH}")


if __name__ == "__main__":
    main()