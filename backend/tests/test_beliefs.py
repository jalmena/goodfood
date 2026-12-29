from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from goodfood.beliefs import Belief, derive
from goodfood.catalogue import Catalogue, load_catalogue

MADRID = ZoneInfo("Europe/Madrid")

FOODS = """
[hake]
name = "merluza"
article = "la"
group = "fish"
place = "fridge"
keeps = 2
freezes = 240
unit = "g"
pack = 400
contains = ["fish"]
diet = "pescatarian"

[spinach]
name = "espinacas"
article = "las"
group = "vegetable"
place = "fridge"
keeps = 5
unit = "g"
pack = 300

[egg]
name = "huevos"
article = "los"
group = "egg"
place = "fridge"
keeps = 28
unit = "piece"
piece = 60
one = "huevo"
many = "huevos"
pack = 12
contains = ["eggs"]
diet = "vegetarian"

[rice]
name = "arroz"
article = "el"
group = "grain"
place = "pantry"
keeps = 730
unit = "g"
pack = 1000

[salt]
name = "sal"
article = "la"
group = "condiment"
place = "pantry"
unit = "g"
pack = 1000
staple = true
"""


@dataclass
class Happened:
    kind: str
    food_id: str | None
    at: datetime
    source: str = "hand"
    amount: float | None = None
    level: str | None = None
    place: str | None = None


def december(day: int, hour: int = 12, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=MADRID)


@pytest.fixture
def foods(tmp_path: Path) -> Catalogue:
    path = tmp_path / "foods.toml"
    path.write_text(FOODS, encoding="utf-8")
    return load_catalogue(path)


def believed(foods: Catalogue, events: list[Happened], day: int, hour: int = 12) -> dict[str, Belief]:
    return derive(events, foods, december(day, hour), MADRID)


def test_food_that_came_in_is_believed_to_be_there_for_as_long_as_it_keeps(foods: Catalogue) -> None:
    hake = believed(foods, [Happened("acquired", "hake", december(1))], day=1)["hake"]
    assert hake.amount == 400  # nobody said how much: what usually comes home at once
    assert (hake.level, hake.place, hake.standing) == ("some", "fridge", "told")
    assert (hake.since, hake.until, hake.days_left) == (date(2026, 12, 1), date(2026, 12, 3), 2)
    assert hake.confidence == 0.9


def test_a_receipt_says_how_much_and_is_trusted_more_than_a_word(foods: Catalogue) -> None:
    events = [Happened("acquired", "hake", december(1), source="receipt", amount=250)]
    hake = believed(foods, events, day=1)["hake"]
    assert (hake.amount, hake.level, hake.confidence) == (250, "some", 0.95)
    plenty = [Happened("acquired", "hake", december(1), source="receipt", amount=900)]
    assert believed(foods, plenty, day=1)["hake"].level == "plenty"  # more than two trays


def test_food_is_counted_on_through_its_last_day_and_not_after(foods: Catalogue) -> None:
    events = [Happened("acquired", "hake", december(1))]
    assert believed(foods, events, day=3)["hake"].days_left == 0

    gone = believed(foods, events, day=4)["hake"]
    assert (gone.amount, gone.level) == (0, "none")
    assert gone.lapsed == date(2026, 12, 3)  # its window closed with no news, which is worth a question
    assert gone.confidence == 0.6


def test_food_bought_late_at_night_does_not_lose_a_day(foods: Catalogue) -> None:
    hake = believed(foods, [Happened("acquired", "hake", december(1, 23, 30))], day=2)["hake"]
    assert (hake.since, hake.until) == (date(2026, 12, 1), date(2026, 12, 3))


def test_cooking_takes_from_what_spoils_first(foods: Catalogue) -> None:
    events = [
        Happened("acquired", "egg", december(1), amount=12),
        Happened("acquired", "egg", december(10), amount=12),
        Happened("used", "egg", december(11), source="cooking", amount=14),
    ]
    eggs = believed(foods, events, day=11)["egg"]
    assert eggs.amount == 10
    assert eggs.until == date(2027, 1, 7)  # the first dozen is gone; these are from the second


def test_using_more_than_there_was_just_empties_the_shelf(foods: Catalogue) -> None:
    events = [Happened("acquired", "egg", december(1), amount=6), Happened("used", "egg", december(2), amount=8)]
    eggs = believed(foods, events, day=2)["egg"]
    assert (eggs.amount, eggs.level, eggs.confidence, eggs.lapsed) == (0, "none", 0.8, None)


def test_food_used_without_goodfood_knowing_it_was_there_leaves_a_guess(foods: Catalogue) -> None:
    eggs = believed(foods, [Happened("used", "egg", december(2), source="cooking", amount=2)], day=2)["egg"]
    assert (eggs.amount, eggs.standing, eggs.confidence) == (0, "assumed", 0.5)


def test_seeing_that_none_is_left_settles_it(foods: Catalogue) -> None:
    events = [Happened("acquired", "egg", december(1)), Happened("observed", "egg", december(2), level="none")]
    eggs = believed(foods, events, day=2)["egg"]
    assert (eggs.amount, eggs.confidence, eggs.standing, eggs.lapsed) == (0, 1.0, "seen", None)


def test_what_somebody_saw_replaces_the_arithmetic(foods: Catalogue) -> None:
    events = [
        Happened("acquired", "egg", december(1), amount=12),
        Happened("observed", "egg", december(5), level="low"),
    ]
    eggs = believed(foods, events, day=5)["egg"]
    assert (eggs.amount, eggs.level, eggs.standing, eggs.confidence) == (3, "low", "seen", 1.0)
    assert eggs.until == date(2026, 12, 29)  # still the eggs of the first of the month


def test_a_look_that_agrees_with_the_arithmetic_keeps_the_finer_figure(foods: Catalogue) -> None:
    events = [
        Happened("acquired", "egg", december(1), amount=5),
        Happened("observed", "egg", december(3), level="some"),
    ]
    assert believed(foods, events, day=3)["egg"].amount == 5


def test_an_exact_count_is_taken_at_its_word(foods: Catalogue) -> None:
    events = [Happened("acquired", "egg", december(1), amount=12), Happened("observed", "egg", december(3), amount=7)]
    assert believed(foods, events, day=3)["egg"].amount == 7


def test_food_found_at_home_with_no_history_is_given_half_its_window(foods: Catalogue) -> None:
    """The first walk through the kitchen: it is there, and nobody knows since when."""
    events = [
        Happened("observed", "spinach", december(10), level="some"),
        Happened("observed", "hake", december(10), level="plenty"),
        Happened("observed", "rice", december(10), level="low"),
    ]
    found = believed(foods, events, day=10)
    assert (found["spinach"].amount, found["spinach"].since) == (300, None)  # "there is some" is a whole bag
    assert found["spinach"].until == date(2026, 12, 12)  # two of its five days
    assert found["hake"].until == date(2026, 12, 11)  # one of its two
    assert found["hake"].amount == 800  # "plenty" is twice what usually comes home
    assert (found["rice"].amount, found["rice"].level) == (250, "low")


def test_confidence_falls_as_days_pass_without_news_and_never_below_half(foods: Catalogue) -> None:
    events = [Happened("acquired", "spinach", december(1)), Happened("acquired", "rice", december(1))]
    assert believed(foods, events, day=1)["spinach"].confidence == 0.9
    assert believed(foods, events, day=4)["spinach"].confidence == 0.63  # three of its five days
    assert believed(foods, events, day=31)["rice"].confidence == 0.79  # long-life food fades slowly

    much_later = derive(events, foods, datetime(2027, 9, 1, 12, tzinfo=MADRID), MADRID)["rice"]
    assert much_later.confidence == 0.45


def test_the_freezer_buys_time_and_coming_out_of_it_costs_it(foods: Catalogue) -> None:
    events = [
        Happened("acquired", "hake", december(1)),
        Happened("moved", "hake", december(2), place="freezer"),
    ]
    frozen = believed(foods, events, day=20)["hake"]
    assert (frozen.place, frozen.amount) == ("freezer", 400)
    assert frozen.until == date(2027, 7, 30)  # 240 days from the day it went in
    assert frozen.confidence > 0.8  # frozen food is not doubted after a fortnight

    events.append(Happened("moved", "hake", december(20), place="fridge"))
    thawed = believed(foods, events, day=20)["hake"]
    assert (thawed.place, thawed.until) == ("fridge", date(2026, 12, 22))


def test_part_of_a_food_can_go_to_the_freezer(foods: Catalogue) -> None:
    events = [
        Happened("acquired", "hake", december(1), amount=600),
        Happened("moved", "hake", december(1), place="freezer", amount=200),
    ]
    hake = believed(foods, events, day=2)["hake"]
    assert (hake.amount, hake.place) == (600, "fridge")  # most of it is still in the fridge
    assert hake.until == date(2026, 12, 3)  # and that part is the one to hurry

    after = believed(foods, events, day=5)["hake"]
    assert (after.amount, after.place) == (200, "freezer")


def test_a_staple_is_assumed_until_somebody_says_it_ran_out(foods: Catalogue) -> None:
    assumed = believed(foods, [], day=1)["salt"]
    assert (assumed.level, assumed.standing, assumed.confidence) == ("some", "assumed", 0.8)

    cooking = [Happened("used", "salt", december(2), source="cooking", amount=5000)]
    assert believed(foods, cooking, day=2)["salt"].level == "some"  # how much is left is not followed

    out = [*cooking, Happened("observed", "salt", december(3), level="none")]
    assert believed(foods, out, day=3)["salt"].level == "none"

    back = [*out, Happened("acquired", "salt", december(4))]
    assert believed(foods, back, day=30)["salt"].level == "some"


def test_only_foods_with_news_and_staples_have_a_belief(foods: Catalogue) -> None:
    assert set(believed(foods, [Happened("acquired", "egg", december(1))], day=1)) == {"egg", "salt"}


def test_what_has_not_happened_yet_and_what_is_not_in_the_catalogue_do_not_count(foods: Catalogue) -> None:
    events = [
        Happened("acquired", "egg", december(20)),
        Happened("acquired", "dragonfruit", december(1)),
        Happened("cooked", None, december(1)),
    ]
    assert set(believed(foods, events, day=10)) == {"salt"}
