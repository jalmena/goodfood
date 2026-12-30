"""The kitchen: what is this household's own about it. Where it keeps each food, and how many portions it cooks.

The catalogue says where a food is usually kept. A household that keeps its onions in the fridge says so
once, and from then on goodfood asks about them there and gives them the shelf life they have there.

A recipe is written for a number of portions, and a household cooks its own: one, for somebody who eats
alone most days. That number is what a dish opens at and what the carta weighs a dish for, with one more
when the guest eats.

A household also shops its own way: some go every few days and some once a week. The days of carta a trip
is made for is what the shopping list plans towards.
"""

from datetime import datetime
from typing import cast, get_args

from sqlalchemy import select
from sqlalchemy.orm import Session

from goodfood.catalogue import Catalogue, Food
from goodfood.db.models import KeptPlace, Preference
from goodfood.events import Place

#: The portions a household cooks at a time until it says otherwise, and the most it may say.
PORTIONS = 1
MOST_PORTIONS = 8
#: The days of carta a shopping trip is made for until the household says otherwise, and what it may say.
HORIZON = 7
SHORTEST_HORIZON = 3
LONGEST_HORIZON = 10


def moved(db: Session) -> dict[str, Place]:
    """The foods this household keeps somewhere else, and where."""
    rows = db.scalars(select(KeptPlace)).all()
    return {row.food_id: cast(Place, row.place) for row in rows if row.place in get_args(Place)}


def its_catalogue(db: Session, catalogue: Catalogue) -> Catalogue:
    """The catalogue as this household keeps it."""
    where = moved(db)
    return catalogue.kept(where) if where else catalogue


def keep(db: Session, food: Food, place: Place, now: datetime) -> None:
    """Say where a food is kept. Saying its usual place takes the note away. `food` is the catalogue's own."""
    row = db.get(KeptPlace, food.id)
    if place == food.place:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(KeptPlace(food_id=food.id, place=place, updated_at=now))
    else:
        row.place, row.updated_at = place, now
    db.flush()


def _said(db: Session, name: str, lowest: int, highest: int, otherwise: int) -> int:
    """A number the household has said, when it has said one that makes sense."""
    kept = db.get(Preference, name)
    said = kept.value if kept is not None else None
    return said if isinstance(said, int) and not isinstance(said, bool) and lowest <= said <= highest else otherwise


def _say(db: Session, name: str, value: int, now: datetime) -> None:
    kept = db.get(Preference, name)
    if kept is None:
        db.add(Preference(name=name, value=value, updated_at=now))
    else:
        kept.value, kept.updated_at = value, now
    db.flush()


def portions(db: Session) -> int:
    """How many portions this household cooks at a time, when nobody says otherwise for a dish."""
    return _said(db, "portions", 1, MOST_PORTIONS, PORTIONS)


def cook_for(db: Session, count: int, now: datetime) -> None:
    """Say how many portions this household cooks at a time."""
    if not 1 <= count <= MOST_PORTIONS:
        raise ValueError(f"a household cooks from 1 to {MOST_PORTIONS} portions at a time")
    _say(db, "portions", count, now)


def horizon(db: Session) -> int:
    """How many days of carta this household shops for in one trip."""
    return _said(db, "horizon", SHORTEST_HORIZON, LONGEST_HORIZON, HORIZON)


def shop_for(db: Session, days: int, now: datetime) -> None:
    """Say how many days of carta a shopping trip is made for."""
    if not SHORTEST_HORIZON <= days <= LONGEST_HORIZON:
        raise ValueError(f"a trip is made for {SHORTEST_HORIZON} to {LONGEST_HORIZON} days of carta")
    _say(db, "horizon", days, now)
