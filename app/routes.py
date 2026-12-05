"""Маршрути: перетворення результатів сервісу на HTTP-відповіді (docs/api-contract.md §3)."""

from typing import Annotated

from fastapi import APIRouter, Path, Request

from app.schemas import IssueCreate
from app.services import IssueService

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
def list_issues(request: Request):
    return _svc(request).list_issues()


@router.get("/issues/{id}")
def get_issue(issue_id: IssueId, request: Request):
    return _svc(request).get_issue(issue_id)
