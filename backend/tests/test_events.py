import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from goodfood.db.models import Event
from goodfood.events import live, record, undo

NOON = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)


def test_what_is_recorded_counts(db: Session) -> None:
    eggs = record(db, "acquired", "hand", food_id="egg", amount=12, place="fridge", at=NOON)
    assert [event.id for event in live(db)] == [eggs.id]
    assert eggs.group_id == eggs.id  # alone, an event is its own group


def test_events_come_back_in_the_order_they_happened_not_the_order_they_were_told(db: Session) -> None:
    today = record(db, "used", "cooking", food_id="egg", amount=2, at=NOON)
    yesterday = record(db, "acquired", "receipt", food_id="egg", amount=12, at=NOON - timedelta(days=1))
    assert [event.id for event in live(db)] == [yesterday.id, today.id]


def test_a_cooking_is_taken_back_whole_and_stays_in_the_log(db: Session) -> None:
    record(db, "acquired", "hand", food_id="egg", amount=12, at=NOON - timedelta(days=1))
    dish = record(db, "cooked", "cooking", recipe_id="tortilla", portions=2, at=NOON)
    record(db, "used", "cooking", food_id="egg", amount=4, group_id=dish.group_id, at=NOON)
    record(db, "used", "cooking", food_id="potato", amount=400, group_id=dish.group_id, at=NOON)
    assert len(live(db)) == 4

    undo(db, dish.group_id)

    assert [event.kind for event in live(db)] == ["acquired"]
    assert db.scalar(select(func.count()).select_from(Event)) == 5  # nothing was deleted; the undo was added


def test_what_was_taken_back_cannot_be_taken_back_again(db: Session) -> None:
    eggs = record(db, "acquired", "hand", food_id="egg", at=NOON)
    undo(db, eggs.group_id)
    with pytest.raises(ValueError, match="already"):
        undo(db, eggs.group_id)


def test_there_is_nothing_to_take_back_in_a_group_that_does_not_exist(db: Session) -> None:
    with pytest.raises(LookupError):
        undo(db, uuid.uuid4())


def test_the_log_can_be_read_for_one_food(db: Session) -> None:
    record(db, "acquired", "hand", food_id="egg", at=NOON)
    record(db, "acquired", "hand", food_id="rice", at=NOON)
    assert [event.food_id for event in live(db, food_id="rice")] == ["rice"]


@pytest.mark.parametrize(
    ("kind", "fields"),
    [
        ("acquired", {}),  # no food
        ("acquired", {"food_id": "egg", "amount": 0}),
        ("used", {"food_id": "egg", "amount": -1}),
        ("observed", {"food_id": "egg"}),  # neither a level nor an amount
        ("observed", {"food_id": "egg", "amount": -1}),
        ("observed", {"food_id": "egg", "level": "heaps"}),
        ("moved", {"food_id": "egg"}),  # no place
        ("moved", {"food_id": "egg", "place": "garage"}),
        ("cooked", {"recipe_id": "tortilla"}),  # no portions
        ("cooked", {"recipe_id": "tortilla", "portions": 0}),
        ("cooked", {"recipe_id": "tortilla", "portions": 2, "food_id": "egg"}),
        ("acquired", {"food_id": "egg", "portions": 2}),
        ("acquired", {"food_id": "egg", "at": datetime(2026, 12, 29, 12, 0)}),  # no time zone
        ("eaten", {"food_id": "egg"}),
        ("undone", {"food_id": "egg"}),  # only `undo` writes these
    ],
)
def test_an_event_that_makes_no_sense_is_refused(db: Session, kind: str, fields: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        record(db, kind, "hand", **fields)  # type: ignore[arg-type]
    assert live(db) == []


def test_an_unknown_source_is_refused(db: Session) -> None:
    with pytest.raises(ValueError, match="source"):
        record(db, "acquired", "telepathy", food_id="egg")  # type: ignore[arg-type]


def test_seeing_that_nothing_is_left_is_an_observation(db: Session) -> None:
    seen = record(db, "observed", "review", food_id="egg", level="none", at=NOON)
    emptied = record(db, "observed", "hand", food_id="rice", amount=0, at=NOON)
    assert {event.id for event in live(db)} == {seen.id, emptied.id}
