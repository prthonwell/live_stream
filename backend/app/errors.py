"""统一业务错误 AppError 与 JSON 错误响应。"""

from fastapi import HTTPException
from fastapi.responses import JSONResponse


class AppError(Exception):
    def __init__(self, http_status: int, code: int, message: str):
        self.http_status = http_status
        self.code = code
        self.message = message
        super().__init__(message)


def ok(data=None, message: str = "ok"):
    return {"code": 0, "message": message, "data": data}


def error_response(exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.http_status,
        content={"code": exc.code, "message": exc.message, "data": None},
    )
