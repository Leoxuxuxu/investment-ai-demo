"""在本地练习库的临时副本中检查约束，不连接外部数据库。"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.repositories import database as db


def counts(engine):
    with Session(engine) as session:
        return {
            model.__tablename__: session.scalar(
                select(func.count()).select_from(model)
            )
            for model in [db.Client, db.Account, db.Document]
        }


def main():
    source = db.DATABASE_PATH.resolve()
    if not source.is_file():
        raise FileNotFoundError("请先运行 python -m src.init_db 初始化练习库")

    with TemporaryDirectory(prefix="investment-db-check-") as folder:
        copy_path = Path(folder) / "constraint_check.db"
        # SQLite备份接口可正确复制数据库；源连接只读。
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(copy_path)) as dest:
                src.backup(dest)
        test_engine = create_engine(f"sqlite:///{copy_path.as_posix()}")
        event.listen(test_engine, "connect", db.enable_foreign_keys)
        try:
            before = counts(test_engine)
            assert before == {"clients": 2, "accounts": 2, "documents": 3}, before
            with test_engine.connect() as connection:
                fk_enabled = connection.execute(text("PRAGMA foreign_keys")).scalar()
            assert fk_enabled == 1

            cases = [
                ("duplicate_account", "A01", "C01", "UNIQUE constraint failed"),
                ("missing_client", "A99", "C99", "FOREIGN KEY constraint failed"),
            ]
            errors = []
            for name, account_id, client_id, expected in cases:
                try:
                    # 每个场景单独事务；异常离开上下文会自动回滚。
                    with Session(test_engine) as session, session.begin():
                        session.add(db.Account(
                            account_id=account_id,
                            client_id=client_id,
                            account_name="约束测试账户",
                        ))
                        session.flush()
                except IntegrityError as exc:
                    message = str(exc.orig)
                    assert expected in message, message
                    errors.append({
                        "case": name,
                        "attempted_account_id": account_id,
                        "attempted_client_id": client_id,
                        "exception": type(exc).__name__,
                        "database_error": message,
                        "rolled_back": True,
                    })
                else:
                    raise AssertionError(f"{name}应被数据库拒绝，但插入成功")
                assert counts(test_engine) == before

            # 用副本确认初始化可重复执行，不覆盖原始练习库。
            with patch.object(db, "engine", test_engine):
                db.create_tables()
                db.insert_sample_data()
                db.insert_sample_data()
            after = counts(test_engine)
            assert after == before
            with test_engine.connect() as connection:
                integrity = connection.execute(text("PRAGMA foreign_key_check")).all()
            assert not integrity
        finally:
            test_engine.dispose()

    # 查询原始练习库行数，确认非法插入没有影响原库。
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as connection:
        original_counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ["clients", "accounts", "documents"]
        }
    assert original_counts == before
    result = {
        "scope": "本地SQLite练习库的临时副本，无外部数据库连接",
        "foreign_keys_enabled": fk_enabled,
        "before": before,
        "cases": errors,
        "after": after,
        "original_database_counts": original_counts,
        "repeat_initialization_keeps_counts": True,
        "foreign_key_check": "passed",
    }
    output = db.PROJECT_ROOT / "outputs" / "db_constraint_errors.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = "# 数据库约束练习记录\n\n实际执行日期：2026-10-26。本地练习库只读复制到临时SQLite文件，非法插入在副本中执行；没有连接公司数据库。\n\n"
    report += "## 实际错误\n\n|场景|尝试插入|实际数据库错误|结果|\n|---|---|---|---|\n"
    for item in errors:
        report += f"|{item['case']}|{item['attempted_account_id']} / {item['attempted_client_id']}|`{item['database_error']}`|捕获IntegrityError并回滚|\n"
    report += "\n## 验证结论\n\n- accounts.account_id已经是主键，具备唯一性，无需重复加一个UNIQUE约束。\n- accounts.client_id外键引用clients.client_id；每次新连接开启PRAGMA foreign_keys=ON。\n- 两次失败操作后，副本行数保持clients=2、accounts=2、documents=3。\n- 副本重复初始化后行数不变，foreign_key_check通过；原始练习库查询也是2、2、3。\n- 错误不能被忽略后继续提交；本例的事务上下文在异常退出时回滚。如果手动管理并复用失败的Session，应先rollback。\n- 外键只保证引用客户存在，不会验证调用者权限，也不会限制每位客户只能有一个账户。\n\n## 重复运行\n\n```bash\npython -m src.check_db_constraints\n```\n\n完整机器记录：outputs/db_constraint_errors.json（本地保留，无需提交）。脚本和本说明由辅导方协助完成，不代表学员已经独立掌握全部写法。\n"
    (db.PROJECT_ROOT / "docs" / "database_constraints.md").write_text(report, encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
