"""The pantry: what goodfood believes is at home, and the few things a person can tell it.

Every one of those things is one event in the log. Nothing is ever edited: what was said by mistake is taken
back (goodfood.events.undo) and the belief is simply worked out again.
"""

import uuid
from datetime import date, datetime, time, tzinfo
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from goodfood import events
from goodfood.beliefs import SHORT_LIFE_DAYS, Belief, derive
from goodfood.catalogue import Catalogue, Food
from goodfood.events import Level, Place

#: A belief in words: at or above each figure.
SURE_FROM = 0.8
LIKELY_FROM = 0.6
#: Food is worth hurrying when this share of its window is left: never fewer than the first number of days,
#: so fish bought today already counts, and never more than the second, so eggs are not rushed a week ahead.
HURRY_SHARE = 0.3
HURRY_DAYS = (2, 4)
#: Food whose window closed with no news is still shown for this many days, so it can be asked about.
ASK_FOR_DAYS = 7

Sureness = Literal["sure", "likely", "doubtful"]


class Item(BaseModel):
    """One food in the pantry: what it is and what goodfood believes about it."""

    food: Food
    belief: Belief
    sureness: Sureness
    #: Whether it is worth using soon.
    hurry: bool


class Change(BaseModel):
    """What came of telling goodfood something: the group of events to take back, and the food as it now stands."""

    group_id: uuid.UUID
    item: Item


def hurry(food: Food, belief: Belief) -> bool:
    """Whether what is there will spoil soon enough to shape the next meals. Frozen and long-life food never does."""
    if belief.days_left is None or belief.amount <= 0 or belief.place == "freezer":
        return False
    if food.keeps is None or food.keeps > SHORT_LIFE_DAYS:
        return False
    least, most = HURRY_DAYS
    return belief.days_left <= min(most, max(least, round(food.keeps * HURRY_SHARE)))


def _item(food: Food, belief: Belief) -> Item:
    if belief.confidence >= SURE_FROM:
        sureness: Sureness = "sure"
    elif belief.confidence >= LIKELY_FROM:
        sureness = "likely"
    else:
        sureness = "doubtful"
    return Item(food=food, belief=belief, sureness=sureness, hurry=hurry(food, belief))


def believed(db: Session, catalogue: Catalogue, now: datetime, zone: tzinfo) -> dict[str, Belief]:
    return derive(events.live(db), catalogue, now, zone)


def look(db: Session, catalogue: Catalogue, now: datetime, zone: tzinfo) -> list[Item]:
    """Everything worth showing: what is there, and what stopped being counted on lately without anybody saying.

    What spoils first comes first, place by place.
    """
    today = now.astimezone(zone).date()
    items = []
    for food_id, belief in believed(db, catalogue, now, zone).items():
        asked_about = belief.lapsed is not None and (today - belief.lapsed).days <= ASK_FOR_DAYS
        if belief.amount > 0 or asked_about:
            items.append(_item(catalogue[food_id], belief))
    places = ("fridge", "freezer", "pantry")
    return sorted(
        items,
        key=lambda item: (
            places.index(item.belief.place),
            item.food.staple,
            item.belief.days_left is None,
            item.belief.days_left or 0,
            item.food.name,
        ),
    )


def one(db: Session, catalogue: Catalogue, food: Food, now: datetime, zone: tzinfo) -> Item:
    """One food as it stands. A food goodfood has never heard of stands at nothing, and it is only a guess."""
    belief = derive(events.live(db, food_id=food.id), catalogue, now, zone).get(food.id)
    if belief is None:
        belief = Belief(food_id=food.id, amount=0, level="none", confidence=0.5, place=food.place, standing="assumed")
    return _item(food, belief)


def saw(
    db: Session,
    food: Food,
    now: datetime,
    *,
    level: Level | None = None,
    amount: float | None = None,
    place: Place | None = None,
) -> uuid.UUID:
    """Somebody looked: there is this much of it, by eye or by count."""
    return events.record(
        db, "observed", "hand", food_id=food.id, at=now, level=level, amount=amount, place=place
    ).group_id


def bought(
    db: Session,
    food: Food,
    now: datetime,
    zone: tzinfo,
    *,
    amount: float | None = None,
    place: Place | None = None,
    on: date | None = None,
) -> uuid.UUID:
    """It came home, today unless another day is given. A day in the future is refused."""
    at = now
    if on is not None:
        if on > now.astimezone(zone).date():
            raise ValueError("food cannot have come home on a day that has not arrived")
        if on < now.astimezone(zone).date():
            at = datetime.combine(on, time(12), tzinfo=zone)
    return events.record(db, "acquired", "hand", food_id=food.id, at=at, amount=amount, place=place).group_id


def moved(db: Session, food: Food, now: datetime, *, place: Place, amount: float | None = None) -> uuid.UUID:
    """It changed place: into the freezer to keep, or out of it to use."""
    return events.record(db, "moved", "hand", food_id=food.id, at=now, place=place, amount=amount).group_id
