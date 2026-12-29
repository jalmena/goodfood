"""The event log: what happened to the food at home, as goodfood was told it or worked it out.

Nothing here is ever changed or deleted. A mistake is taken back by a later event that undoes it, so the
log can always say why goodfood believes what it believes.
"""

import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal, get_args

from sqlalchemy import select
from sqlalchemy.orm import Session

from goodfood.db.models import Event
from goodfood.db.types import utcnow
from goodfood.ids import uuid7

#: Food came in; food went out; somebody looked and said how much there is; food changed place; a dish was made.
Kind = Literal["acquired", "used", "observed", "moved", "cooked"]
#: How goodfood came to know.
Source = Literal["hand", "list", "receipt", "dictation", "cooking", "review"]
Level = Literal["none", "low", "some", "plenty"]
Place = Literal["fridge", "freezer", "pantry"]

#: The kind of the event that takes a group back. It is written by `undo`, never by `record`.
UNDONE = "undone"


def record(
    db: Session,
    kind: Kind,
    source: Source,
    *,
    at: datetime | None = None,
    group_id: uuid.UUID | None = None,
    food_id: str | None = None,
    amount: float | None = None,
    level: Level | None = None,
    place: Place | None = None,
    recipe_id: str | None = None,
    portions: float | None = None,
    detail: dict[str, Any] | None = None,
) -> Event:
    """Add one event. Events that share a `group_id` are taken back together."""
    _check(kind, source, at, food_id, amount, level, place, recipe_id, portions)
    event = Event(
        id=uuid7(),
        kind=kind,
        source=source,
        at=at or utcnow(),
        food_id=food_id,
        amount=amount,
        level=level,
        place=place,
        recipe_id=recipe_id,
        portions=portions,
        detail=detail,
    )
    event.group_id = group_id or event.id
    db.add(event)
    db.flush()
    return event


def undo(db: Session, group_id: uuid.UUID, *, source: Source = "hand") -> Event:
    """Take a group of events back. They stay in the log and stop counting."""
    if db.scalar(select(Event.id).where(Event.group_id == group_id, Event.kind != UNDONE).limit(1)) is None:
        raise LookupError("there are no events in that group")
    if db.scalar(select(Event.id).where(Event.undoes == group_id).limit(1)) is not None:
        raise ValueError("that group was already taken back")
    event = Event(id=uuid7(), kind=UNDONE, source=source, at=utcnow(), undoes=group_id)
    event.group_id = event.id
    db.add(event)
    db.flush()
    return event


def live(db: Session, *, food_id: str | None = None) -> Sequence[Event]:
    """The events that count, oldest first: everything that was not taken back."""
    taken_back = select(Event.undoes).where(Event.kind == UNDONE, Event.undoes.is_not(None))
    query = select(Event).where(Event.kind != UNDONE, Event.group_id.not_in(taken_back))
    if food_id is not None:
        query = query.where(Event.food_id == food_id)
    return db.scalars(query.order_by(Event.at, Event.recorded_at, Event.id)).all()


def _check(
    kind: str,
    source: str,
    at: datetime | None,
    food_id: str | None,
    amount: float | None,
    level: str | None,
    place: str | None,
    recipe_id: str | None,
    portions: float | None,
) -> None:
    """Refuse an event that would not make sense, before it reaches a log that cannot be edited."""
    if kind not in get_args(Kind):
        raise ValueError(f"unknown kind of event: {kind!r}")
    if source not in get_args(Source):
        raise ValueError(f"unknown source: {source!r}")
    if level is not None and level not in get_args(Level):
        raise ValueError(f"unknown level: {level!r}")
    if place is not None and place not in get_args(Place):
        raise ValueError(f"unknown place: {place!r}")
    if at is not None and at.tzinfo is None:
        raise ValueError("the moment of an event needs a time zone")

    if kind == "cooked":
        if recipe_id is None or portions is None or portions <= 0:
            raise ValueError("a cooked dish needs its recipe and a positive number of portions")
        if food_id is not None:
            raise ValueError("a cooked dish names a recipe; the food it used goes in events of its own")
        return

    if food_id is None:
        raise ValueError(f"an event of kind {kind!r} needs a food")
    if portions is not None:
        raise ValueError("only a cooked dish has portions")
    if kind == "observed":
        if level is None and amount is None:
            raise ValueError("an observation says a level or an amount")
        if amount is not None and amount < 0:
            raise ValueError("an amount cannot be negative")
        return
    if amount is not None and amount <= 0:
        raise ValueError("an amount that came in, went out or moved is positive")
    if kind == "moved" and place is None:
        raise ValueError("a move says where the food went")
