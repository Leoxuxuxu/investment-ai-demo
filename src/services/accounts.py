class AccountNotFoundError(Exception):
    pass


def get_account(account_id: str, accounts: dict) -> dict:
    """只依赖账户ID和普通字典，不读取HTTP对象或固定数据源。"""
    account = accounts.get(account_id)
    if account is None:
        raise AccountNotFoundError("账户不存在")
    return account.copy()
