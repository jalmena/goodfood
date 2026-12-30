"""What goodfood believes is at home, worked out from the event log.

Nothing here is stored. A belief is worked out again from the events whenever it is needed, so it can always
be explained and taking an event back needs no repair.

The rules, in short. Food comes in as lots, each with the last day it is counted on. Using food takes it
from the lot that spoils first. Somebody looking and saying how much there is overrides the arithmetic. A
lot nobody confirmed is assumed gone when its window closes. Confidence starts from how goodfood came to
know and falls as days pass without news. A staple is assumed to be there until somebody says it is not.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from typing import Literal, Protocol, cast, get_args

from pydantic import BaseModel

from goodfood.catalogue import Catalogue, Food
from goodfood.events import Level, Place

#: How sure goodfood is right after hearing that food came in, by how it heard.
SURE = {"receipt": 0.95, "review": 0.95, "cooking": 0.9, "list": 0.9, "hand": 0.9, "dictation": 0.8}
#: A staple nobody has mentioned is assumed to be there, with this much confidence.
ASSUMED = 0.8
#: Days food lasts in the freezer when the catalogue does not say, and in the fridge once it comes out.
FROZEN_DAYS = 90
THAWED_DAYS = 2
#: Without news, confidence falls over the food's own window when it is this short, in days...
SHORT_LIFE_DAYS = 30
#: ...and over this many days when it is longer, or frozen.
LONG_LIFE_HORIZON = 120
#: What a level judged by eye means, in what usually comes home at once. "There is some" is one of those: a
#: head of broccoli, a tin, a tray. Anything less would leave a cook short of what the word promised.
SHARE = {"none": 0.0, "low": 0.25, "some": 1.0, "plenty": 2.0}
#: The share up to which an amount still reads as "low", and as "some".
LOW_UP_TO = 0.35
SOME_UP_TO = 1.5

#: Somebody looked; goodfood was told it came in; or goodfood only supposes.
Standing = Literal["seen", "told", "assumed"]


class LoggedEvent(Protocol):
    """What the derivation needs of an event. The database row fits, and so does anything a test builds."""

    @property
    def kind(self) -> str: ...
    @property
    def source(self) -> str: ...
    @property
    def at(self) -> datetime: ...
    @property
    def food_id(self) -> str | None: ...
    @property
    def amount(self) -> float | None: ...
    @property
    def level(self) -> str | None: ...
    @property
    def place(self) -> str | None: ...


class Belief(BaseModel):
    food_id: str
    #: The best guess, in the food's own unit.
    amount: float
    level: Level
    #: From 0 to 1.
    confidence: float
    place: Place
    #: The last day goodfood counts on the part of it that spoils first.
    until: date | None = None
    days_left: int | None = None
    #: The day the oldest of it came in, when goodfood knows.
    since: date | None = None
    standing: Standing
    #: The day goodfood stopped counting on it because its window closed with no news. Worth a question.
    lapsed: date | None = None


@dataclass
class _Lot:
    amount: float
    place: Place
    came: date | None
    until: date | None
    sure: float


def derive(events: Iterable[LoggedEvent], catalogue: Catalogue, now: datetime, zone: tzinfo) -> dict[str, Belief]:
    """Beliefs for every food the log mentions and for every staple, as of `now`.

    Days are counted in the household's own time zone, so food bought at night does not lose a day.
    """
    today = now.astimezone(zone).date()
    by_food: dict[str, list[LoggedEvent]] = {}
    for event in events:
        if event.food_id is not None and event.food_id in catalogue and event.at <= now:
            by_food.setdefault(event.food_id, []).append(event)

    beliefs = {}
    for food in catalogue:
        history = sorted(by_food.get(food.id, []), key=lambda event: event.at)
        if history or food.staple:
            beliefs[food.id] = _believe(food, history, today, zone)
    return beliefs


def _believe(food: Food, history: Sequence[LoggedEvent], today: date, zone: tzinfo) -> Belief:
    lots: list[_Lot] = []
    standing: Standing = "assumed"
    news: date | None = None  # the last day goodfood heard anything first-hand
    seen_empty = False
    if food.staple:
        lots.append(_Lot(food.pack, food.place, None, None, ASSUMED))

    for event in history:
        day = event.at.astimezone(zone).date()
        said = cast(Place, event.place) if event.place in get_args(Place) else None
        if event.kind == "acquired":
            place = said or food.place
            amount = event.amount if event.amount is not None else food.pack
            if food.staple:
                lots.clear()  # a staple is there or it is not; how much is not followed
            lots.append(_Lot(amount, place, day, _until(food, place, day), SURE.get(event.source, 0.8)))
            standing, news, seen_empty = "told", day, False
        elif event.kind == "used":
            if not food.staple:
                _take(lots, event.amount if event.amount is not None else food.pack * SHARE["low"])
        elif event.kind == "moved" and said is not None:
            _move(lots, food, said, day, event.amount)
        elif event.kind == "observed":
            _see(lots, food, event, said, day)
            standing, news, seen_empty = "seen", day, not lots

    lapsed: date | None = None
    kept = []
    for lot in lots:
        if lot.until is not None and lot.until < today:
            lapsed = lot.until if lapsed is None else max(lapsed, lot.until)
        else:
            kept.append(lot)

    amount = sum(lot.amount for lot in kept)
    if amount <= 0:
        if lapsed is not None:
            confidence = 0.6  # nobody said it was eaten; its time simply ran out
        elif seen_empty:
            confidence = 1.0
        elif standing == "assumed":
            confidence = 0.5  # used without goodfood ever knowing it was there: what is left is anybody's guess
        else:
            confidence = 0.8
        return Belief(
            food_id=food.id,
            amount=0,
            level="none",
            confidence=confidence,
            place=food.place,
            standing=standing,
            lapsed=lapsed,
        )

    first = min((lot.until for lot in kept if lot.until is not None), default=None)
    came = [lot.came for lot in kept if lot.came is not None]
    start = sum(lot.sure * lot.amount for lot in kept) / amount
    frozen = any(lot.place == "freezer" for lot in kept)
    return Belief(
        food_id=food.id,
        amount=round(amount, 2),
        level=_level(amount / food.pack),
        confidence=round(start * _fading(food, news, today, frozen), 2),
        place=max(kept, key=lambda lot: lot.amount).place,
        until=first,
        days_left=(first - today).days if first else None,
        since=min(came) if came else None,
        standing=standing,
    )


def _until(food: Food, place: Place, day: date) -> date | None:
    """The last day to count on food that came to that place on that day. Food with no shelf life has none."""
    days = food.window(place)
    if days is None and place == "freezer" and food.place != "freezer":
        days = FROZEN_DAYS
    return day + timedelta(days=days) if days else None


def _spoils_first(lot: _Lot) -> tuple[bool, date]:
    return (lot.until is None, lot.until or date.max)


def _take(lots: list[_Lot], amount: float) -> None:
    """Use food up, from the lot that spoils first. Using more than there was just empties the shelf."""
    for lot in sorted(lots, key=_spoils_first):
        used = min(lot.amount, amount)
        lot.amount -= used
        amount -= used
        if amount <= 0:
            break
    lots[:] = [lot for lot in lots if lot.amount > 0]


def _move(lots: list[_Lot], food: Food, place: Place, day: date, amount: float | None) -> None:
    """Change the place of what is there, or of part of it. The freezer buys time; coming out of it costs it."""
    moved = []
    left = amount
    for lot in sorted(lots, key=_spoils_first):
        if lot.place == place or (left is not None and left <= 0):
            continue
        part = lot.amount if left is None else min(lot.amount, left)
        lot.amount -= part
        if left is not None:
            left -= part
        if place == "freezer":
            until = _until(food, "freezer", day)
        elif lot.place == "freezer":
            until = day + timedelta(days=min(THAWED_DAYS, food.keeps or THAWED_DAYS))
        else:
            until = lot.until
        moved.append(_Lot(part, place, lot.came, until, lot.sure))
    lots[:] = [lot for lot in lots if lot.amount > 0] + moved


def _see(lots: list[_Lot], food: Food, event: LoggedEvent, place: Place | None, day: date) -> None:
    """Somebody looked. What they saw replaces what the arithmetic said, and goodfood is sure again."""
    have = sum(lot.amount for lot in lots)
    if event.amount is not None:
        target = event.amount
    elif event.level == _level(have / food.pack):
        target = have  # what was believed already reads as that level: keep the finer figure
    else:
        target = food.pack * SHARE.get(event.level or "some", SHARE["some"])

    if target < have:
        _take(lots, have - target)
    elif target > have:
        # More than goodfood knew of, and nobody said when it came: count on half its window from today.
        where = place or food.place
        until = _until(food, where, day)
        if until is not None and where != "freezer":
            until = day + (until - day) / 2
        lots.append(_Lot(target - have, where, None, until, 1.0))
    for lot in lots:
        lot.sure = 1.0
        if place is not None:
            lot.place = place


def _level(share: float) -> Level:
    if share <= 0:
        return "none"
    if share <= LOW_UP_TO:
        return "low"
    if share <= SOME_UP_TO:
        return "some"
    return "plenty"


def _fading(food: Food, news: date | None, today: date, frozen: bool) -> float:
    """The share of its confidence a belief keeps as days pass with no news. Never less than half."""
    if news is None or food.staple:
        return 1.0
    short = food.keeps is not None and food.keeps <= SHORT_LIFE_DAYS and not frozen
    horizon = food.keeps if short and food.keeps else LONG_LIFE_HORIZON
    return max(0.5, 1 - 0.5 * (today - news).days / horizon)
