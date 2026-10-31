from typing import Annotated
from unittest import result

from fastapi import APIRouter, Depends, HTTPException, Path, File, UploadFile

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

from fastapi import Response

from src.repositories.upload_batches import save_batch, get_batch
from src.services.reports import build_error_csv

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from typing import Annotated
import os
import jwt

from src.services.auth import authenticate_user, create_access_token
from src.repositories.auth_users import get_user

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



from src.schemas import UploadResponse
from src.services.uploads import MAX_UPLOAD_BYTES, UploadValidationError, clean_uploaded_csv


@router.post(
    "/uploads",
    response_model=UploadResponse,
    status_code=200,
    responses={code: {"model": ErrorResponse} for code in (400, 413, 415, 422, 500)},
)
async def upload_cashflows(file: Annotated[UploadFile, File(description="UTF-8 CSV，最大1 MiB")]):
    """校验上传文件并返回清洗结果，不保存文件或写入数据库。"""
    try:
        if not (file.filename or "").lower().endswith(".csv"):
            raise HTTPException(415, "仅支持.csv文件")
        # MIME由客户端提供，只作为辅助检查；仍需解析CSV内容。
        if file.content_type not in {"text/csv", "application/csv", "application/vnd.ms-excel", "application/octet-stream", "text/plain"}:
            raise HTTPException(415, "文件类型不支持")
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "文件不能超过1 MiB")
        try:
            result = clean_uploaded_csv(content)

            # 保存该批次的清洗结果，让报告接口可以按ID查到它
            batch_id = save_batch(result)

            return {
               "batch_id": batch_id,
                **result,
            }
        except UploadValidationError as exc:
            raise HTTPException(400, str(exc)) from exc
    finally:
        await file.close()


@router.get(
    "/reports/{batch_id}",
    responses={
        200: {
            "description": "下载异常行CSV",
            "content": {"text/csv": {}},
        },
        404: {"model": ErrorResponse, "description": "上传批次不存在"},
        409: {"model": ErrorResponse, "description": "该批次没有异常行"},
        500: {"model": ErrorResponse, "description": "报告生成失败"},
    },
)
def download_error_report(batch_id: str):
    """按上传批次ID导出异常行CSV。"""
    batch = get_batch(batch_id)

    if batch is None:
        raise HTTPException(
            status_code=404,
            detail="上传批次不存在",
        )

    if batch["error_count"] == 0:
        raise HTTPException(
            status_code=409,
            detail="该批次没有异常行",
        )

    try:
        csv_text = build_error_csv(batch)
    except Exception as exc:
        # 交给项目统一的500处理器，不返回成功下载响应
        raise HTTPException(
            status_code=500,
            detail="异常报告生成失败",
        ) from exc

    filename = f"errors-{batch_id}.csv"

    return Response(
        content="\\ufeff" + csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


@router.post("/login")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = authenticate_user(form.username, form.password)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {
        "access_token": create_access_token(user["username"]),
        "token_type": "bearer",
    }


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]):
    secret = os.environ.get("JWT_SECRET")
    if not secret:
        raise HTTPException(status_code=500, detail="认证配置缺失")

    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        username = payload.get("sub")
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=401,
            detail="登录凭据无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = get_user(username) if username else None
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="登录凭据无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {"username": username}


@router.get("/auth/me")
def read_current_user(
    current_user: Annotated[dict, Depends(get_current_user)],
):
    return current_user