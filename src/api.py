from datetime import date as Date
from decimal import Decimal
from typing import Annotated
from fastapi import FastAPI, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field

import logging
import uuid
from pathlib import Path as FilePath

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

app = FastAPI(title="投资资料处理助手")


output_dir = FilePath(__file__).resolve().parent.parent / "outputs"
output_dir.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("investment_api")
logger.setLevel(logging.INFO)
logger.propagate = False

if not logger.handlers:
    handler = logging.FileHandler(
        output_dir / "api.log",
        encoding="utf-8",
    )
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s"
        )
    )
    logger.addHandler(handler)


class CashflowInput(BaseModel):
    """定义现金流输入数据及校验规则。"""

    # 拒绝模型中没有定义的额外字段。
    model_config = ConfigDict(extra="forbid")

    client_id: str = Field(
        pattern=r"^C[0-9]{2}$",
        description="大写C加两位数字，例如C01",
    )

    account_id: str = Field(
        pattern=r"^A[0-9]{2}$",
        description="大写A加两位数字，例如A01",
    )

    date: Date = Field(
        description="现金流日期，例如2026-07-01",
    )

    amount: Decimal = Field(
        allow_inf_nan=False,
        description="有限金额，允许正数、负数和零",
    )


class HealthResponse(BaseModel):
    status: str


class ClientResponse(BaseModel):
    client_id: str
    client_name: str


class AccountResponse(BaseModel):
    account_id: str
    client_id: str
    account_name: str


class CashflowResponse(BaseModel):
    client_id: str
    account_id: str
    date: Date
    amount: Decimal


class ErrorItem(BaseModel):
    field: str
    type: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    request_id: str
    details: list[ErrorItem] = Field(default_factory=list)


@app.get(
    "/health",
    response_model=HealthResponse,
    status_code=200,
)
def health():
    """确认服务可以正常响应。"""
    return {"status": "ok"}


@app.get(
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


@app.get(
    "/accounts/{account_id}",
    response_model=AccountResponse,
    status_code=200,
    responses={
    404: {"model": ErrorResponse, "description": "账户不存在"},
    422: {"model": ErrorResponse, "description": "参数验证失败"},
    500: {"model": ErrorResponse, "description": "服务内部错误"},
    },
)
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


@app.post(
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


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: list[ErrorItem] | None = None,
    headers: dict[str, str] | None = None,
):
    body = ErrorResponse(
        code=code,
        message=message,
        request_id=request.state.request_id,
        details=details or [],
    )

    response_headers = dict(headers or {})
    response_headers["X-Request-ID"] = request.state.request_id

    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
        headers=response_headers,
    )


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex

    response = await call_next(request)

    response.headers["X-Request-ID"] = request.state.request_id

    logger.info(
        "request_id=%s method=%s status=%s",
        request.state.request_id,
        request.method,
        response.status_code,
    )

    return response


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(
    request: Request,
    exc: StarletteHTTPException,
):
    if exc.status_code >= 500:
        return error_response(
            request,
            exc.status_code,
            "INTERNAL_ERROR",
            "服务内部错误，请稍后重试",
            headers=exc.headers,
        )

    messages = {
        400: "请求内容有误",
        401: "请先登录",
        403: "无权访问",
        404: "请求的资源不存在",
        405: "请求方法不支持",
    }

    message = messages.get(
        exc.status_code,
        "请求未能完成",
    )

    # 仅放行当前代码中明确允许公开的业务提示。
    if exc.status_code == 404 and exc.detail == "账户不存在":
        message = "账户不存在"

    return error_response(
        request,
        exc.status_code,
        "NOT_FOUND" if exc.status_code == 404 else f"HTTP_{exc.status_code}",
        message,
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request,
    exc: RequestValidationError,
):
    details = [
        ErrorItem(
            field=".".join(str(part) for part in error["loc"]),
            type=error["type"],
        )
        for error in exc.errors()
    ]

    return error_response(
        request,
        422,
        "VALIDATION_ERROR",
        "输入格式有误，请检查指定字段",
        details=details,
    )


@app.exception_handler(Exception)
async def handle_internal_error(
    request: Request,
    exc: Exception,
):
    logger.error(
        "request_id=%s 未处理的内部异常",
        request.state.request_id,
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    return error_response(
        request,
        500,
        "INTERNAL_ERROR",
        "服务内部错误，请稍后重试",
    )