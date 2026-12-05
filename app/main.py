"""Фабрика застосунку.

Запуск (лише фабрика, без глобального app, щоб імпорт у тестах не створював data/issues.db):
    python -m uvicorn app.main:create_app --factory --host 127.0.0.1
"""

from fastapi import FastAPI

from app import database
from app.errors import install_handlers
from app.routes import router
from app.services import IssueService


def create_app(db_path: str | None = None) -> FastAPI:
    """db_path: явний шлях (тести) або ISSUES_DB_PATH, або data/issues.db."""
    path = database.resolve_db_path(db_path)
    database.init_db(path)
    app = FastAPI(title="Mini Issue Tracker", version="0.2.0")
    app.state.service = IssueService(path)
    install_handlers(app)
    app.include_router(router)
    return app
