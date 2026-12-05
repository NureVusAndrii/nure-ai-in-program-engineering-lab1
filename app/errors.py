"""Доменні винятки й перетворення помилок на формат docs/api-contract.md §1–§2."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class IssueNotFound(Exception):
    def __init__(self, issue_id: int):
        self.issue_id = issue_id


class InvalidTransition(Exception):
    def __init__(self, current: str, requested: str):
        self.current, self.requested = current, requested


class IssueClosed(Exception):
    def __init__(self, issue_id: int):
        self.issue_id = issue_id


# pydantic error type -> reason з api-contract.md §1
_REASONS = {
    "missing": "required",
    "extra_forbidden": "unknown_field",
    "string_too_short": "length_out_of_range",
    "string_too_long": "length_out_of_range",
    "literal_error": "invalid_enum",
    "enum": "invalid_enum",
    "unknown_user": "unknown_user",
    "empty_update": "empty_update",
}


def _detail(err: dict) -> dict:
    loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
    etype = err.get("type", "")
    field = "body" if etype == "json_invalid" else (".".join(loc) or "body")
    if err.get("input", ...) is None and loc and etype != "missing":
        reason = "null_not_allowed"
    elif etype in _REASONS:
        reason = _REASONS[etype]
    else:
        reason = "invalid_type"
    return {"field": field, "reason": reason}


def _error(status: int, code: str, message: str, details: list | None = None) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "details": details or []}}
    return JSONResponse(status_code=status, content=body)


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = []
        for d in map(_detail, exc.errors()):
            if d not in details:
                details.append(d)
        return _error(422, "VALIDATION_ERROR", "Request data is invalid", details)

    @app.exception_handler(IssueNotFound)
    async def _not_found(_: Request, exc: IssueNotFound):
        return _error(404, "ISSUE_NOT_FOUND", f"Issue {exc.issue_id} not found")

    @app.exception_handler(InvalidTransition)
    async def _transition(_: Request, exc: InvalidTransition):
        msg = f"Transition {exc.current} -> {exc.requested} is not allowed"
        return _error(409, "INVALID_STATUS_TRANSITION", msg)

    @app.exception_handler(IssueClosed)
    async def _closed(_: Request, exc: IssueClosed):
        msg = f"Issue {exc.issue_id} is CLOSED and cannot be edited"
        return _error(409, "ISSUE_CLOSED", msg)
