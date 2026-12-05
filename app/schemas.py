"""Вхідні схеми (docs/requirements.md §6). Лише форма запиту, без бізнес-правил."""

from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
)
from pydantic_core import PydanticCustomError

Status = Literal["OPEN", "IN_PROGRESS", "CLOSED"]
Priority = Literal["low", "medium", "high"]

KNOWN_USER_IDS = (1, 2)  # тестовий довідник; ті самі id засіває database.init_db


def _known_user(value: int) -> int:
    if value not in KNOWN_USER_IDS:
        raise PydanticCustomError("unknown_user", "User {value} does not exist", {"value": value})
    return value


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
# Опис не нормалізується (D-03): довжина рахується як є.
Description = Annotated[str, StringConstraints(max_length=2000)]
CommentText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
UserId = Annotated[int, AfterValidator(_known_user)]


class StrictModel(BaseModel):
    # strict: "1", 1.0, true не є цілим; forbid: невідоме поле -> unknown_field
    model_config = ConfigDict(strict=True, extra="forbid")


class IssueCreate(StrictModel):
    title: Title
    description: Description = ""
    priority: Priority = "medium"


class IssueUpdate(StrictModel):
    """PATCH /issues/{id}: відсутній ключ = не змінювати (P-01).

    title/description/priority мають тип без None: явний null -> 422 (P-03).
    assignee_id допускає null = зняти призначення (P-02).
    """

    title: Title = None  # type: ignore[assignment]
    description: Description = None  # type: ignore[assignment]
    priority: Priority = None  # type: ignore[assignment]
    assignee_id: UserId | None = None

    @model_validator(mode="before")
    @classmethod
    def _not_empty(cls, data):
        if isinstance(data, dict) and not data:
            raise PydanticCustomError("empty_update", "At least one field is required")
        return data

    def changes(self) -> dict:
        return {name: getattr(self, name) for name in self.model_fields_set}


class StatusUpdate(StrictModel):
    status: Status


class CommentCreate(StrictModel):
    author_id: UserId
    text: CommentText
