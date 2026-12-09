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
from fastapi.responses import JSONResponse, FileResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.api.routes import router
from src.services.auth import TokenSigningUnavailable
from src.schemas import ErrorItem, ErrorResponse

import json
from time import perf_counter

from src.logging_utils import (
    SafeExceptionFormatter,
    request_fields,
    log_internal_exception,
)


app = FastAPI(title="投资资料处理助手")

@app.get("/demo", include_in_schema=False)
def demo_page():
    page = FilePath(__file__).resolve().parent / "static" / "demo.html"
    return FileResponse(page)

@app.get("/demo/samples/c01.csv", include_in_schema=False)
def demo_cashflow_sample():
    path = FilePath(__file__).resolve().parent / "static" / "c01.csv"
    return FileResponse(path, media_type="text/csv", filename="c01.csv")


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
        SafeExceptionFormatter(
            "%(asctime)s %(levelname)s %(message)s"
        )
    )
    logger.addHandler(handler)


@app.middleware("http")
async def log_request(request: Request, call_next):
    started = perf_counter()

    request.state.request_id = uuid.uuid4().hex
    request.state.user_ref = None
    request.state.client_ref = None
    request.state.exception_type = None

    status_code = 500

    try:
        try:
            response = await call_next(request)
        except Exception as exc:
            # 未处理异常在这里转换为统一500响应。
            # 诊断日志由现有的内部异常处理函数负责。
            response = await handle_internal_error(request, exc)

        status_code = response.status_code
        response.headers["X-Request-ID"] = request.state.request_id

        return response

    finally:
        duration_ms = round(
            (perf_counter() - started) * 1000,
            2,
        )

        data = {
            "event": "request_finished",
            **request_fields(request),
            "duration_ms": duration_ms,
            "status": status_code,
            "exception_type": request.state.exception_type,
        }

        if status_code >= 500:
            level = logging.ERROR
        elif status_code >= 400:
            level = logging.WARNING
        else:
            level = logging.INFO

        logger.log(
            level,
            json.dumps(data, ensure_ascii=False),
        )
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


@app.exception_handler(TokenSigningUnavailable)
async def handle_signing_unavailable(request: Request, exc: TokenSigningUnavailable):
    request.state.exception_type = type(exc).__name__
    log_internal_exception(logger, request, exc)
    return error_response(request, 503, "LOGIN_UNAVAILABLE", "登录服务尚未就绪，请联系演示管理员。")


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(
    request: Request,
    exc: StarletteHTTPException,
):
    request.state.exception_type = type(exc).__name__

    if exc.status_code >= 500:
        log_internal_exception(logger, request, exc)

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

    # 上传提示只允许公开固定提示或必需列名，不返回原始异常内容。
    upload_messages = {
        400: {"CSV不能为空", "CSV不能有重复列名", "CSV某行字段数量与表头不一致", "CSV必须使用UTF-8编码", "CSV格式无法解析"},
        413: {"文件不能超过1 MiB"},
        415: {"仅支持.csv文件", "文件类型不支持"},
    }
    if isinstance(exc.detail, str) and exc.detail in upload_messages.get(exc.status_code, set()):
        message = exc.detail
    if exc.status_code == 400 and isinstance(exc.detail, str) and exc.detail.startswith("CSV缺少必需列："):
        columns = exc.detail.removeprefix("CSV缺少必需列：").split(", ")
        if columns and set(columns) <= {"client_id", "account_id", "date", "amount"}:
            message = exc.detail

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
    request.state.exception_type = type(exc).__name__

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
    request.state.exception_type = type(exc).__name__

    log_internal_exception(logger, request, exc)

    return error_response(
        request,
        500,
        "INTERNAL_ERROR",
        "服务内部错误，请稍后重试",
    )


app.include_router(router)