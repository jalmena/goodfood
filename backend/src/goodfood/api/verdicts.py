"""What the owner says of a dish after cooking it."""

import uuid
from typing import Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, model_validator

from goodfood import events, verdicts
from goodfood.api.deps import Now
from goodfood.db.session import DbSession
from goodfood.verdicts import Liking, Remark

router = APIRouter(prefix="/api/v1/verdicts", tags=["verdicts"])


class Told(BaseModel):
    """One thing or several, said a tap at a time. What is not mentioned stays as it was."""

    liking: Liking | None = None
    #: Everything to remember for the next time, not what changed: what is left out is no longer said.
    remarks: list[Remark] | None = None
    #: The owner would rather not say how it was: the menu stops asking.
    passed: bool | None = None

    @model_validator(mode="after")
    def _said_once(self) -> Self:
        if self.remarks is not None and len(set(self.remarks)) != len(self.remarks):
            raise ValueError("a thing to remember is said once")
        return self


class Heard(BaseModel):
    """What is kept about a cooking."""

    group_id: uuid.UUID
    recipe_id: str
    liking: Liking | None
    remarks: list[Remark]


@router.put("/{group_id}")
def say(group_id: uuid.UUID, told: Told, db: DbSession, now: Now) -> Heard:
    """Say how a dish that was cooked turned out, what to remember the next time, or that you would rather not."""
    try:
        row = verdicts.say(
            db, events.live(db), group_id, now, liking=told.liking, remarks=told.remarks, passed=told.passed
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail="There is no such cooking.") from error
    return Heard.model_validate(row, from_attributes=True)
