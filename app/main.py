"""Фабрика застосунку.

Запуск (лише фабрика, без глобального app, щоб імпорт у тестах не створював data/issues.db):
    python -m uvicorn app.main:create_app --factory --host 127.0.0.1
"""

import os

from fastapi import FastAPI

from app import database
from app.errors import install_handlers
from app.providers import provider_from_env
from app.routes import router
from app.services import IssueService
from app.triage import TriageService

_FROM_ENV = object()


def create_app(db_path: str | None = None, provider=_FROM_ENV,
               triage_mode: str | None = None) -> FastAPI:
    """db_path: явний шлях (тести) або ISSUES_DB_PATH, або data/issues.db.

    provider (FR-08): об'єкт із generate(prompt, schema) або None (= disabled); якщо не
    передано — TRIAGE_PROVIDER (disabled за замовчуванням). triage_mode: basic | agent,
    інакше TRIAGE_MODE (basic за замовчуванням).
    """
    path = database.resolve_db_path(db_path)
    database.init_db(path)
    app = FastAPI(title="Mini Issue Tracker", version="0.4.0")
    app.state.service = IssueService(path)
    if provider is _FROM_ENV:
        provider = provider_from_env()
    mode = triage_mode or os.environ.get("TRIAGE_MODE", "basic")
    app.state.triage = TriageService(provider, mode)
    app.state.last_triage_run = None
    install_handlers(app)
    app.include_router(router)
    return app
