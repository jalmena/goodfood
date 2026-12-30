"""What this household has said about how it cooks."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from goodfood import kitchen
from goodfood.api.deps import Now
from goodfood.db.session import DbSession

router = APIRouter(prefix="/api/v1/kitchen", tags=["kitchen"])


class Kitchen(BaseModel):
    #: The portions a dish opens at and the carta weighs it for. One more is counted when the guest eats.
    portions: int = Field(ge=1, le=kitchen.MOST_PORTIONS)


@router.get("")
def read(db: DbSession) -> Kitchen:
    """How this household cooks."""
    return Kitchen(portions=kitchen.portions(db))


@router.put("")
def say(said: Kitchen, db: DbSession, now: Now) -> Kitchen:
    """Say how many portions this household cooks at a time."""
    kitchen.cook_for(db, said.portions, now)
    return Kitchen(portions=kitchen.portions(db))
