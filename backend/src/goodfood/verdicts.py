"""What the owner says about a dish after cooking it.

Marking a dish as cooked is one tap, and it is the moment the owner knows what goodfood cannot: whether the
dish is worth repeating, and what to remember the next time. What they say is kept beside the cooking it
speaks of, so taking the cooking back takes what was said along with it.

Nothing here is ever demanded. What is said changes something that can be seen: a dish worth repeating comes
back sooner and says so, one that did not convince stays off the menu for a while, and the dish itself
remembers what to do differently. What is not said is asked once more, on the menu, after the meal, and then
forgotten.
"""

import uuid
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from typing import Literal, cast, get_args

from sqlalchemy import select
from sqlalchemy.orm import Session

from goodfood.db.models import Event, Verdict
from goodfood.recipes import Recipe

#: Worth repeating, fine, or not convincing.
Liking = Literal["again", "fine", "no"]
#: What to remember for the next time: it took longer than the recipe says, it wanted longer in the oven, it
#: came out short, there was too much.
Remark = Literal["longer", "underdone", "little", "plenty"]
#: A dish that did not convince stays off the menu, and out of a shopping trip, for this many days.
RESTS = 56
#: The menu asks how a dish was once this long has gone since it was cooked, and for no longer than this.
ASK_AFTER = timedelta(minutes=30)
ASK_FOR = timedelta(hours=36)
#: The ways of using the oven. A dish that uses none of them cannot have wanted longer in it.
OVEN = frozenset({"forced-air", "crisp", "grill", "microwave", "steamer"})


@dataclass(frozen=True)
class Liked:
    """How much the owner liked a dish the last time they said, and the day they had cooked it."""

    liking: Liking
    on: date

    def rests(self, today: date) -> bool:
        """Whether the dish is kept off the menu: it did not convince, and that was not long enough ago."""
        return self.liking == "no" and (today - self.on).days < RESTS


def remarks_for(recipe: Recipe) -> list[Remark]:
    """What may be said of this dish, in the order it is offered."""
    oven = bool(OVEN & set(recipe.needs))
    return [remark for remark in get_args(Remark) if remark != "underdone" or oven]


def _cookings(log: Sequence[Event]) -> list[Event]:
    return [event for event in log if event.kind == "cooked" and event.recipe_id]


def heard(db: Session, log: Sequence[Event]) -> dict[uuid.UUID, Verdict]:
    """What was said of each cooking that still counts. `log` is the events that were not taken back."""
    cooked = {event.group_id for event in _cookings(log)}
    return {row.group_id: row for row in db.scalars(select(Verdict)).all() if row.group_id in cooked}


def liked(log: Sequence[Event], said: Mapping[uuid.UUID, Verdict], zone: tzinfo) -> dict[str, Liked]:
    """For each dish, how much it was liked the last time somebody said."""
    known: dict[str, Liked] = {}
    for event in _cookings(log):  # oldest first, so the last word is the one that stays
        row = said.get(event.group_id)
        if row is not None and row.liking in get_args(Liking):
            known[cast(str, event.recipe_id)] = Liked(cast(Liking, row.liking), event.at.astimezone(zone).date())
    return known


def last_time(log: Sequence[Event], said: Mapping[uuid.UUID, Verdict], recipe_id: str) -> Verdict | None:
    """What was said the last time this dish was cooked and anything was said of it."""
    for event in reversed(_cookings(log)):
        row = said.get(event.group_id)
        if event.recipe_id == recipe_id and row is not None and (row.liking or row.remarks):
            return row
    return None


def to_ask(log: Sequence[Event], said: Mapping[uuid.UUID, Verdict], now: datetime) -> Event | None:
    """The cooking the menu asks about, if any.

    It is the last one, when nobody has said how it was or that they would rather not say, once there has
    been time to eat it and before a day and a half has gone. An older one is never asked about.
    """
    cookings = _cookings(log)
    if not cookings:
        return None
    last = cookings[-1]
    row = said.get(last.group_id)
    if row is not None and (row.liking is not None or row.passed_at is not None):
        return None
    return last if ASK_AFTER <= now - last.at <= ASK_FOR else None


def say(
    db: Session,
    log: Sequence[Event],
    group_id: uuid.UUID,
    now: datetime,
    *,
    liking: Liking | None = None,
    remarks: Collection[str] | None = None,
    passed: bool | None = None,
) -> Verdict:
    """Keep what the owner says of a cooking. What they leave unsaid stays as it was.

    `passed` is the owner saying they would rather not be asked how it was.
    """
    cooking = next((event for event in _cookings(log) if event.group_id == group_id), None)
    if cooking is None:
        raise LookupError("there is no such cooking")
    row = db.get(Verdict, group_id)
    if row is None:
        row = Verdict(group_id=group_id, recipe_id=cooking.recipe_id, remarks=[])
        db.add(row)
    if liking is not None:
        row.liking = liking
    if remarks is not None:
        row.remarks = [remark for remark in get_args(Remark) if remark in remarks]
    if passed:
        row.passed_at = now
    row.said_at = now
    db.flush()
    return row
