"""The pantry, and taking back what was said by mistake."""

import uuid
from datetime import date
from typing import Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from goodfood import events, pantry
from goodfood.api.deps import Foods, Now, Zone
from goodfood.catalogue import Food
from goodfood.db.session import DbSession
from goodfood.events import Level, Place
from goodfood.ids import uuid7
from goodfood.pantry import Change, Item

router = APIRouter(prefix="/api/v1", tags=["pantry"])


class Seen(BaseModel):
    """How much there is, judged by eye or counted. One of the two."""

    level: Level | None = None
    amount: float | None = Field(default=None, ge=0)
    place: Place | None = None

    @model_validator(mode="after")
    def _one_of_the_two(self) -> Self:
        if (self.level is None) == (self.amount is None):
            raise ValueError("say a level or an amount, one of the two")
        return self


class Bought(BaseModel):
    """It came home. Without an amount it is what usually comes home at once; without a day, today."""

    amount: float | None = Field(default=None, gt=0)
    place: Place | None = None
    on: date | None = None


class Moved(BaseModel):
    place: Place
    amount: float | None = Field(default=None, gt=0)


class Glance(BaseModel):
    food_id: str
    level: Level


class Review(BaseModel):
    """A walk through the kitchen: what was seen, food by food. What is not named was not looked at."""

    seen: list[Glance] = Field(min_length=1, max_length=400)

    @model_validator(mode="after")
    def _each_food_once(self) -> Self:
        named = [glance.food_id for glance in self.seen]
        if len(set(named)) != len(named):
            raise ValueError("a food is named once in a review")
        return self


class Reviewed(BaseModel):
    """The group to take back, and how many foods it holds."""

    group_id: uuid.UUID
    count: int


def _food(foods: Foods, food_id: str) -> Food:
    food = foods.get(food_id)
    if food is None:
        raise HTTPException(status_code=404, detail="There is no such food in the catalogue.")
    return food


@router.get("/pantry")
def look(db: DbSession, foods: Foods, now: Now, zone: Zone) -> list[Item]:
    """What goodfood believes is at home, place by place and by name, and after it what every kitchen has."""
    return pantry.look(db, foods, now, zone)


@router.post("/pantry/review")
def review(said: Review, db: DbSession, foods: Foods, now: Now) -> Reviewed:
    """A walk through the kitchen in one go. It is one group, so one undo takes all of it back."""
    for glance in said.seen:
        _food(foods, glance.food_id)
    group = uuid7()
    for glance in said.seen:
        events.record(db, "observed", "review", food_id=glance.food_id, at=now, level=glance.level, group_id=group)
    return Reviewed(group_id=group, count=len(said.seen))


@router.post("/pantry/{food_id}/seen")
def seen(food_id: str, said: Seen, db: DbSession, foods: Foods, now: Now, zone: Zone) -> Change:
    """Somebody looked and says how much there is. It overrides whatever goodfood had worked out."""
    food = _food(foods, food_id)
    group = pantry.saw(db, food, now, level=said.level, amount=said.amount, place=said.place)
    return Change(group_id=group, item=pantry.one(db, foods, food, now, zone))


@router.post("/pantry/{food_id}/bought")
def bought(food_id: str, said: Bought, db: DbSession, foods: Foods, now: Now, zone: Zone) -> Change:
    """Food came home."""
    food = _food(foods, food_id)
    try:
        group = pantry.bought(db, food, now, zone, amount=said.amount, place=said.place, on=said.on)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return Change(group_id=group, item=pantry.one(db, foods, food, now, zone))


@router.post("/pantry/{food_id}/moved")
def moved(food_id: str, said: Moved, db: DbSession, foods: Foods, now: Now, zone: Zone) -> Change:
    """Food changed place: into the freezer to keep, or out of it to use."""
    food = _food(foods, food_id)
    group = pantry.moved(db, food, now, place=said.place, amount=said.amount)
    return Change(group_id=group, item=pantry.one(db, foods, food, now, zone))


@router.post("/events/{group_id}/undo", status_code=204)
def undo(group_id: uuid.UUID, db: DbSession) -> None:
    """Take back what was said. It stays in the log and stops counting."""
    try:
        events.undo(db, group_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail="There is nothing to take back under that id.") from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail="That was already taken back.") from error
