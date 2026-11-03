"""CSV文件解析；只处理普通字节，不依赖HTTP请求对象。"""
import csv
import io
from src.services.cleaning import clean_cashflows
import json
import logging

logger = logging.getLogger("investment_api")
MAX_UPLOAD_BYTES = 1024 * 1024
REQUIRED_COLUMNS = {"client_id", "account_id", "date", "amount"}


class UploadValidationError(ValueError):
    pass


def _clean_uploaded_csv(content: bytes):
    if not content:
        raise UploadValidationError("CSV不能为空")
    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)):
            raise UploadValidationError("CSV不能有重复列名")
        missing = REQUIRED_COLUMNS - set(headers)
        if missing:
            raise UploadValidationError("CSV缺少必需列：" + ", ".join(sorted(missing)))
        records = []
        for record in reader:
            if None in record or any(v is None for v in record.values()):
                raise UploadValidationError("CSV某行字段数量与表头不一致")
            records.append(record)
    except UnicodeDecodeError as exc:
        raise UploadValidationError("CSV必须使用UTF-8编码") from exc
    except csv.Error as exc:
        raise UploadValidationError("CSV格式无法解析") from exc
    clean, errors = clean_cashflows(records)
    return {"total_rows": len(records), "clean_count": len(clean),
            "error_count": len(errors), "clean": clean, "errors": errors}


def clean_uploaded_csv(
    content: bytes,
    request_id: str | None = None,
):
    try:
        result = _clean_uploaded_csv(content)
    except UploadValidationError as exc:
        logger.warning(
            json.dumps(
                {
                    "event": "upload_validation_failed",
                    "request_id": request_id,
                    "exception_type": type(exc).__name__,
                    "reason_code": "INVALID_CSV",
                },
                ensure_ascii=False,
            )
        )
        raise

    logger.info(
        json.dumps(
            {
                "event": "upload_cleaned",
                "request_id": request_id,
                "total_rows": result["total_rows"],
                "clean_count": result["clean_count"],
                "error_count": result["error_count"],
            },
            ensure_ascii=False,
        )
    )

    return result
