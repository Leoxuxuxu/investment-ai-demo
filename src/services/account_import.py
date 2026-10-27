from sqlalchemy.orm import Session

from src.repositories.database import Account


def import_accounts(engine, records):
    """整批提交；相同账户相同内容跳过，同编号不同内容报错回滚。"""
    inserted = 0
    with Session(engine) as session:
        try:
            for record in records:
                existing = session.get(Account, record["account_id"])

                if existing is not None:
                    if (
                        existing.client_id != record["client_id"]
                        or existing.account_name != record["account_name"]
                    ):
                        raise ValueError(
                            f"账户{record['account_id']}已存在，但客户或名称不同"
                        )
                    # 这是完整重复记录，不新增、不覆盖。
                    continue

                session.add(Account(**record))
                # 仍未提交；后续出错时本批所有新增都会回滚。
                session.flush()
                inserted += 1

            session.commit()
        except Exception:
            session.rollback()
            raise

    # 返回实际新增数量，而不是输入条数。
    return inserted
