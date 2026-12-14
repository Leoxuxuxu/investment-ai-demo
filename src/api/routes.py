from typing import Annotated, Literal
from unittest import result
from fastapi import APIRouter, Depends, HTTPException, Path, File, UploadFile, Response, status, Request, Form, Query
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.responses import StreamingResponse
import os
import jwt
import json
import asyncio
import logging
from contextlib import aclosing
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field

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
from src.repositories.upload_batches import save_batch, get_batch, DuplicateBatchError
from src.services.reports import build_error_csv
from src.services.auth import authenticate_user, create_access_token
from src.repositories.auth_users import get_user
from src.services.permissions import (
    allowed_client_ids,
    can_access_client,
    USER_PERMISSIONS,
    KNOWN_CLIENTS,
)
from src.schemas import ClientPermissionUpdate, UploadResponse, FeedbackInput
from src.logging_utils import anonymous_ref
from src.services.uploads import MAX_UPLOAD_BYTES, UploadValidationError, clean_uploaded_csv
from src.repositories.documents import get_documents_source
from src.services.search import search_documents
from src.practice_sse import mock_fragments
from src.repositories.feedback import save_feedback, save_retrieval
from src.practice_m2_evaluation import load_knowledge
from src.practice_offline_retrieval import retrieve
from src.practice_live_rag import RAGAnswer, live_answer
from src.practice_grounded_answer import validate_citations


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


# 将现有 get_current_user 函数完整移动到这里，
# 保留其 JWT 验证、用户查找和返回值。
def get_current_user(
    request: Request,
    token: Annotated[str, Depends(oauth2_scheme)],
):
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

    request.state.user_ref = anonymous_ref("user", username)

    return {"username": username}


def require_admin(
    current_user: Annotated[dict, Depends(get_current_user)],
):
    permission = USER_PERMISSIONS.get(
        current_user["username"],
        {},
    )

    if permission.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="仅管理员可修改客户授权",
        )

    return current_user


def require_client_access(
    request: Request,
    current_user: dict,
    client_id: str,
) -> None:
    request.state.client_ref = anonymous_ref(
        "client",
        client_id,
    )

    if not can_access_client(current_user["username"], client_id):
        raise HTTPException(
            status_code=403,
            detail="无权访问该客户的数据",
        )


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
    current_user: Annotated[dict, Depends(get_current_user)],
    request: Request,
):
    try:
        account = get_account(account_id, accounts)
    except AccountNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="账户不存在",
        ) from exc

    require_client_access(
        request, current_user, account["client_id"]
    )

    return account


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
def get_clients(
    current_user: Annotated[dict, Depends(get_current_user)],
):
    clients = [
        {"client_id": "C01", "client_name": "模拟客户一"},
        {"client_id": "C02", "client_name": "模拟客户二"},
    ]

    allowed = allowed_client_ids(current_user["username"])

    return [
        client
        for client in clients
        if client["client_id"] in allowed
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
def create_cashflow(
    cashflow: CashflowInput,
    current_user: Annotated[dict, Depends(get_current_user)],
    accounts: Annotated[dict, Depends(get_accounts_source)],
    request: Request,
):
    require_client_access(
        request, current_user, cashflow.client_id
    )

    account = accounts.get(cashflow.account_id)
    if account is None or account["client_id"] != cashflow.client_id:
        raise HTTPException(
            status_code=400,
            detail="账户与客户不匹配",
        )

    return cashflow


@router.post(
    "/uploads",
    response_model=UploadResponse,
    status_code=200,
    responses={code: {"model": ErrorResponse} for code in (400, 403, 409, 413, 415, 422, 500)},
)
async def upload_cashflows(
    request: Request,
    file: Annotated[
        UploadFile,
        File(description="UTF-8 CSV，最大1 MiB"),
    ],
    client_id: Annotated[
        str,
        Form(pattern=r"^C[0-9]{2}$"),
    ],
    current_user: Annotated[dict, Depends(get_current_user)],
    accounts: Annotated[dict, Depends(get_accounts_source)],
):
    """校验上传文件并返回清洗结果，不保存文件或写入数据库。"""
    try:
        require_client_access(
            request, current_user, client_id
        )
        if not (file.filename or "").lower().endswith(".csv"):
            raise HTTPException(415, "仅支持.csv文件")
        # MIME由客户端提供，只作为辅助检查；仍需解析CSV内容。
        if file.content_type not in {"text/csv", "application/csv", "application/vnd.ms-excel", "application/octet-stream", "text/plain"}:
            raise HTTPException(415, "文件类型不支持")
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "文件不能超过1 MiB")
        try:
            result = clean_uploaded_csv(
                content,
                request_id=request.state.request_id,
            )

            # 正常行和异常行都必须检查，避免异常报告泄露其他客户信息。
            all_records = [
                *result["clean"],
                *(error["record"] for error in result["errors"]),
            ]

            for record in all_records:
                if record.get("client_id") != client_id:
                    raise HTTPException(
                        status_code=403,
                        detail="文件包含不属于目标客户的记录",
                    )

                account = accounts.get(record.get("account_id"))
                if account is None or account["client_id"] != client_id:
                    raise HTTPException(
                        status_code=400,
                        detail="文件中存在无效账户或客户账户关系不匹配",
                    )

            # 保存该批次的清洗结果，让报告接口可以按ID查到它
            try:
                batch_id = save_batch(result, client_id)
            except DuplicateBatchError as exc:
                raise HTTPException(
                    status_code=409,
                    detail="该批次已导入，请勿重复提交",
                ) from exc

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
def download_error_report(
    batch_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    request: Request,
):
    """按上传批次ID导出异常行CSV。"""
    batch = get_batch(batch_id)

    if batch is None:
        raise HTTPException(
            status_code=404,
            detail="上传批次不存在",
        )

    require_client_access(
        request, current_user, batch.get("client_id", "")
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
        content="\ufeff" + csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


@router.post("/login")
def login(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
):
    user = authenticate_user(form.username, form.password)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    request.state.user_ref = anonymous_ref(
        "user",
        user["username"],
    )

    return {
        "access_token": create_access_token(user["username"]),
        "token_type": "bearer",
    }


@router.get("/auth/me")
def read_current_user(
    current_user: Annotated[dict, Depends(get_current_user)],
):
    return current_user


@router.get("/search")
def search(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    current_user: Annotated[dict, Depends(get_current_user)],
    documents: Annotated[list[dict], Depends(get_documents_source)],
    request: Request,
):
    query = q.strip()
    if not query:
        raise HTTPException(422, "检索词不能为空")

    allowed = allowed_client_ids(current_user["username"])

    documents_found = search_documents(query, documents, allowed)
    save_retrieval(
        request.state.request_id,
        current_user["username"],
        documents_found,
    )
    return documents_found


@router.put("/admin/users/{username}/clients")
def update_client_permissions(
    username: str,
    body: ClientPermissionUpdate,
    admin_user: Annotated[dict, Depends(require_admin)],
):
    target = USER_PERMISSIONS.get(username)

    if target is None:
        raise HTTPException(404, "用户不存在")

    # 此入口只调整普通用户的客户范围。
    if target["role"] != "analyst":
        raise HTTPException(400, "此接口只能修改普通用户授权")

    requested = set(body.client_ids)

    if not requested <= KNOWN_CLIENTS:
        raise HTTPException(422, "包含未知客户ID")

    USER_PERMISSIONS[username] = {
        **target,
        "client_ids": requested,
    }

    return {
        "username": username,
        "client_ids": sorted(requested),
    }


@router.get("/version", tags=["system"])
def get_version() -> dict[str, str]:
    """返回应用版本，不包含配置或密钥。"""
    return {"version": "v2"}


@router.get("/demo/stream")
async def stream_demo(mode: Literal["normal", "timeout", "error"] = "normal"):
    stream_id = uuid4().hex[:12]
    logger = logging.getLogger("uvicorn.error")

    async def events():
        count = 0
        outcome = "interrupted"
        logger.info("stream_open id=%s mode=%s", stream_id, mode)

        try:
            async with aclosing(mock_fragments(mode)) as source:
                while True:
                    try:
                        text = await asyncio.wait_for(anext(source), timeout=2)
                    except StopAsyncIteration:
                        break

                    count += 1
                    payload = json.dumps({"text": text}, ensure_ascii=False)
                    yield f"event: chunk\ndata: {payload}\n\n"

        except TimeoutError:
            outcome = "timeout"
            yield 'event: stream_error\ndata: {"code":"TIMEOUT"}\n\n'
        except RuntimeError:
            outcome = "error"
            logger.exception("stream_generation_failed id=%s", stream_id)
            yield 'event: stream_error\ndata: {"code":"GENERATION_FAILED"}\n\n'
        else:
            outcome = "done"
            yield f"event: done\ndata: {count}\n\n"
        finally:
            logger.info("stream_closed id=%s outcome=%s", stream_id, outcome)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


@router.post("/feedback", status_code=201)
def submit_feedback(
    body: FeedbackInput,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    result = save_feedback(
        source_request_id=body.source_request_id,
        username=current_user["username"],
        rating=body.rating,
        category=body.category,
        description=body.description,
    )
    if result is None:
        raise HTTPException(404, "找不到可反馈的检索记录")
    return result


class RAGQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: str = Field(pattern=r"^C[0-9]{2}$")
    question: str = Field(min_length=1, max_length=500)


@router.post("/rag/ask", response_model=RAGAnswer)
def ask_rag(
    body: RAGQuestion,
    request: Request,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    # 1. 检查客户权限
    require_client_access(
        request,
        current_user,
        body.client_id,
    )

    username = current_user["username"]
    allowed_clients = allowed_client_ids(username)

    # 2. 加载知识库
    chunks, originals, index = load_knowledge()

    # 3. 执行混合检索
    status, candidates = retrieve(
        body.question,
        username,
        body.client_id,
        chunks,
        index,
    )

    if status == "forbidden":
        raise HTTPException(
            status_code=403,
            detail="无权访问",
        )

    # 4. 检查所有候选证据
    hits = []

    for candidate in candidates:
        chunk = originals[candidate["chunk_id"]]

        if (
            candidate["client_id"] != body.client_id
            or chunk["client_id"] != body.client_id
        ):
            raise HTTPException(
                status_code=403,
                detail="无权访问",
            )

        hits.append(chunk)

    # 5. 调用真实模型
    result = live_answer(
        body.question,
        hits,
        allowed_clients=allowed_clients,
        client_id=body.client_id,
    )

    # 6. 验证引用
    try:
        validate_citations(
            result,
            hits,
            originals,
            allowed_clients=allowed_clients,
            client_id=body.client_id,
        )
    except PermissionError:
        raise HTTPException(403, "无权访问")
    except ValueError:
        raise HTTPException(502, "引用验证失败")

    return result