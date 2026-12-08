"""Маршрути: перетворення результатів сервісу на HTTP-відповіді (docs/api-contract.md §3)."""

from typing import Annotated

from fastapi import APIRouter, Path, Request

from app.schemas import (
    CommentCreate,
    IssueCreate,
    IssueUpdate,
    Priority,
    Status,
    StatusUpdate,
)
from app.services import IssueService
from app.triage import TriageResponse

router = APIRouter()


# {id} у шляху (api-contract.md §1); у помилках поле називається "id"
IssueId = Annotated[int, Path(alias="id")]


def _svc(request: Request) -> IssueService:
    return request.app.state.service


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/users")
def list_users(request: Request):
    return _svc(request).list_users()


@router.post("/issues", status_code=201)
def create_issue(body: IssueCreate, request: Request):
    return _svc(request).create_issue(body)


@router.get("/issues")
def list_issues(request: Request, status: Status | None = None, priority: Priority | None = None):
    return _svc(request).list_issues(status, priority)


@router.get("/issues/{id}")
def get_issue(issue_id: IssueId, request: Request):
    return _svc(request).get_issue(issue_id)


@router.patch("/issues/{id}")
def update_issue(issue_id: IssueId, body: IssueUpdate, request: Request):
    return _svc(request).update_issue(issue_id, body)


@router.patch("/issues/{id}/status")
def update_status(issue_id: IssueId, body: StatusUpdate, request: Request):
    return _svc(request).update_status(issue_id, body)


@router.post("/issues/{id}/comments", status_code=201)
def add_comment(issue_id: IssueId, body: CommentCreate, request: Request):
    return _svc(request).add_comment(issue_id, body)


@router.get("/issues/{id}/comments")
def list_comments(issue_id: IssueId, request: Request):
    return _svc(request).list_comments(issue_id)


@router.post("/issues/{id}/triage", response_model=TriageResponse)
def triage_issue(issue_id: IssueId, request: Request):
    """FR-08: порада для наявної заявки; 404 — до будь-якого виклику провайдера."""
    issue = _svc(request).get_issue(issue_id)
    run = request.app.state.triage.triage_text(issue["id"], issue["title"], issue["description"])
    request.app.state.last_triage_run = run  # журнал перебігу для тестів і демонстрації
    return run.response
