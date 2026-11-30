from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def handle_error(_request: Request, exc: ApiError):
    return JSONResponse(
        status_code=exc.status,
        content={
            "code": exc.code,
            "message": exc.message,
            "field_errors": {},
        },
    )


def handle_validation(_request: Request, exc: RequestValidationError):
    fields = {".".join(map(str, err["loc"][1:])) or "body": err["msg"] for err in exc.errors()}
    return JSONResponse(
        status_code=422,
        content={
            "code": "invalid_request",
            "message": "Check the highlighted fields.",
            "field_errors": fields,
        },
    )
