from typing import Annotated

from fastapi import FastAPI, HTTPException, Path

app = FastAPI(title="投资资料处理助手")


@app.get("/health")
def health():
    """确认服务可以正常响应。"""
    return {"status": "ok"}


@app.get("/clients")
def get_clients():
    """返回模拟客户清单。"""
    return [
        {
            "client_id": "C01",
            "client_name": "模拟客户一",
        },
        {
            "client_id": "C02",
            "client_name": "模拟客户二",
        },
    ]


# 模拟账户数据，以账户ID为键，方便查找。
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


@app.get("/accounts/{account_id}")
def get_account(
    account_id: Annotated[
        str,
        Path(
            pattern=r"^A[0-9]{2}$",
            description="账户ID：大写A开头，后接两位数字，例如A01、A02。",
        ),
    ],
):
    """根据账户ID查询模拟账户；格式合法但不存在时返回404。"""
    account = ACCOUNTS.get(account_id)

    if account is None:
        raise HTTPException(
            status_code=404,
            detail="账户不存在",
        )

    return account