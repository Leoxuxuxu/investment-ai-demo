from datetime import date as Date
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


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



class UploadRowError(BaseModel):
    row: int
    record: dict[str, str]
    reason: str


class UploadResponse(BaseModel):
    total_rows: int
    clean_count: int
    error_count: int
    clean: list[CashflowResponse]
    errors: list[UploadRowError]


class UploadResponse(BaseModel):
    batch_id: str
    total_rows: int
    clean_count: int
    error_count: int
    clean: list[CashflowResponse]
    errors: list[UploadRowError]


class ClientPermissionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_ids: list[str]


class FeedbackInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_request_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    rating: int = Field(ge=1, le=5, strict=True)
    category: Literal["helpful", "irrelevant", "missing_evidence", "other"]
    description: str = Field(min_length=1, max_length=300)