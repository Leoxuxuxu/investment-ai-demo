from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path

from src.schemas import (
    HealthResponse,
    ClientResponse,
    AccountResponse,
    CashflowInput,
    CashflowResponse,
    ErrorResponse,
)
from src.services.accounts import (
    AccountNotFoundError,
    get_account,
)

from src.repositories.accounts import get_accounts_source

router = APIRouter()


@router.get(
    "/accounts/{account_id}",
    response_model=AccountResponse,
    status_code=200,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
def read_account(
    account_id: Annotated[
        str,
        Path(pattern=r"^A[0-9]{2}$"),
    ],
    accounts: Annotated[dict, Depends(get_accounts_source)],
):
    try:
        return get_account(account_id, accounts)
    except AccountNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="账户不存在",
        ) from exc


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=200,
)
def health():
    """确认服务可以正常响应。"""
    return {"status": "ok"}


@router.get(
    "/clients",
    response_model=list[ClientResponse],
    status_code=200,
)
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


@router.post(
    "/cashflows",
    response_model=CashflowResponse,
    status_code=200,
    responses={
    422: {"model": ErrorResponse, "description": "输入验证失败"},
    500: {"model": ErrorResponse, "description": "服务内部错误"},
    },
)
def create_cashflow(cashflow: CashflowInput):
    """校验并返回数据，暂不创建或保存记录。"""
    return cashflow

