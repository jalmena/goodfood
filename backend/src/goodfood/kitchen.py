"""The kitchen: what is this household's own about it. For now, where it keeps each food.

The catalogue says where a food is usually kept. A household that keeps its onions in the fridge says so
once, and from then on goodfood asks about them there and gives them the shelf life they have there.
"""

from datetime import datetime
from typing import cast, get_args

from sqlalchemy import select
from sqlalchemy.orm import Session

from goodfood.catalogue import Catalogue, Food
from goodfood.db.models import KeptPlace
from goodfood.events import Place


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
