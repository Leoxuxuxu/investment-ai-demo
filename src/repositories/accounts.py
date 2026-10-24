ACCOUNTS = {
    "A01": {
        "account_id": "A01",
        "client_id": "C01",
        "account_name": "模拟账户一",
    },
    "A02": {
        "account_id": "A02",
        "client_id": "C02",
        "account_name": "模拟账户二",
    },
}


def find_account(account_id):
    return ACCOUNTS.get(account_id)

def get_accounts_source():
    """提供默认模拟数据源；查询接口仅使用它读取数据。"""
    return ACCOUNTS
