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
    #: The days of carta a shopping trip is made for.
    horizon: int = Field(ge=kitchen.SHORTEST_HORIZON, le=kitchen.LONGEST_HORIZON)


class Said(BaseModel):
    """What the household says about itself. What it does not mention stays as it was."""

    portions: int | None = Field(default=None, ge=1, le=kitchen.MOST_PORTIONS)
    horizon: int | None = Field(default=None, ge=kitchen.SHORTEST_HORIZON, le=kitchen.LONGEST_HORIZON)


def _as_it_is(db: DbSession) -> Kitchen:
    return Kitchen(portions=kitchen.portions(db), horizon=kitchen.horizon(db))


@router.get("")
def read(db: DbSession) -> Kitchen:
    """How this household cooks and shops."""
    return _as_it_is(db)


@router.put("")
def say(said: Said, db: DbSession, now: Now) -> Kitchen:
    """Say how many portions this household cooks at a time, how many days it shops for, or both."""
    if said.portions is not None:
        kitchen.cook_for(db, said.portions, now)
    if said.horizon is not None:
        kitchen.shop_for(db, said.horizon, now)
    return _as_it_is(db)
