"""Маршрути: перетворення результатів сервісу на HTTP-відповіді (docs/api-contract.md §3)."""

from fastapi import APIRouter, Request

from app.services import IssueService

router = APIRouter()


def _svc(request: Request) -> IssueService:
    return request.app.state.service


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/users")
def list_users(request: Request):
    return _svc(request).list_users()
