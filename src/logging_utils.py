import hashlib
import hmac
import json
import logging
import secrets
from pathlib import Path


# 本地练习使用进程内随机密钥，不打印、不写入日志。
_LOG_KEY = secrets.token_bytes(32)


def anonymous_ref(kind: str, value: str) -> str:
    message = f"{kind}:{value}".encode("utf-8")

    return hmac.new(
        _LOG_KEY,
        message,
        hashlib.sha256,
    ).hexdigest()[:24]


def request_fields(request) -> dict:
    route = request.scope.get("route")

    return {
        "request_id": request.state.request_id,
        "user_ref": getattr(request.state, "user_ref", None),
        "client_ref": getattr(request.state, "client_ref", None),
        "method": request.method,
        "route": getattr(route, "path", "<unmatched>"),
    }


class SafeExceptionFormatter(logging.Formatter):
    """保留异常类型、文件名、函数和行号，不输出异常原文或变量。"""

    def formatException(self, exc_info):
        _, exc, _ = exc_info
        chain = []
        seen = set()

        while exc is not None and id(exc) not in seen:
            seen.add(id(exc))
            frames = []
            tb = exc.__traceback__

            while tb is not None:
                frames.append({
                    "file": Path(
                        tb.tb_frame.f_code.co_filename
                    ).name,
                    "function": tb.tb_frame.f_code.co_name,
                    "line": tb.tb_lineno,
                })
                tb = tb.tb_next

            chain.append({
                "type": type(exc).__name__,
                "frames": frames,
            })

            if exc.__cause__ is not None:
                exc = exc.__cause__
            elif not exc.__suppress_context__:
                exc = exc.__context__
            else:
                exc = None

        return json.dumps(
            {"exception_chain": chain},
            ensure_ascii=False,
        )


def log_internal_exception(logger, request, exc):
    data = {
        "event": "internal_error",
        **request_fields(request),
        "exception_type": type(exc).__name__,
    }

    logger.error(
        json.dumps(data, ensure_ascii=False),
        exc_info=(type(exc), exc, exc.__traceback__),
    )