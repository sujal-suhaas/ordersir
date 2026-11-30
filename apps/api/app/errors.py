from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, current=None):
        self.status = status
        self.code = code
        self.message = message
        self.current = current


def handle_error(_request: Request, exc: ApiError):
    return JSONResponse(
        status_code=exc.status,
        content={
            "code": exc.code,
            "message": exc.message,
            "field_errors": {},
            **({"current": jsonable_encoder(exc.current)} if exc.current is not None else {}),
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
