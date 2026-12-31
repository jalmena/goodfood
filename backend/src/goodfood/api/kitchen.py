"""What this household has said about how it cooks."""

from typing import get_args

from fastapi import APIRouter
from pydantic import BaseModel, Field

from goodfood import kitchen
from goodfood.api.deps import AppSettings, Now
from goodfood.config import Settings
from goodfood.db.session import DbSession
from goodfood.recipes import Equipment

router = APIRouter(prefix="/api/v1/kitchen", tags=["kitchen"])


class Kitchen(BaseModel):
    #: The portions a dish opens at and the menu weighs it for. One more is counted when the guest eats.
    portions: int = Field(ge=1, le=kitchen.MOST_PORTIONS)
    #: The days of menu a shopping trip is made for.
    horizon: int = Field(ge=kitchen.SHORTEST_HORIZON, le=kitchen.LONGEST_HORIZON)
    #: What the kitchen has, of what a recipe may ask for. A dish that needs anything else is not offered.
    equipment: list[Equipment]


class Said(BaseModel):
    """What the household says about itself. What it does not mention stays as it was."""

    portions: int | None = Field(default=None, ge=1, le=kitchen.MOST_PORTIONS)
    horizon: int | None = Field(default=None, ge=kitchen.SHORTEST_HORIZON, le=kitchen.LONGEST_HORIZON)
    #: Everything the kitchen has, not what changed: what is left out, the kitchen does not have.
    equipment: list[Equipment] | None = None


def _as_it_is(db: DbSession, settings: Settings) -> Kitchen:
    has = kitchen.equipment(db, settings.equipment)
    return Kitchen(
        portions=kitchen.portions(db),
        horizon=kitchen.horizon(db),
        equipment=[name for name in get_args(Equipment) if has is None or name in has],
    )


@router.get("")
def read(db: DbSession, settings: AppSettings) -> Kitchen:
    """How this household cooks and shops, and what it cooks with."""
    return _as_it_is(db, settings)


@router.put("")
def say(said: Said, db: DbSession, settings: AppSettings, now: Now) -> Kitchen:
    """Say how many portions this household cooks at a time, how many days it shops for, or what its kitchen has."""
    if said.portions is not None:
        kitchen.cook_for(db, said.portions, now)
    if said.horizon is not None:
        kitchen.shop_for(db, said.horizon, now)
    if said.equipment is not None:
        kitchen.equip(db, said.equipment, now)
    return _as_it_is(db, settings)
