from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from conftest import MakeClient

MADRID = ZoneInfo("Europe/Madrid")


class Clock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = datetime(2026, 12, 1, 12, tzinfo=MADRID)

    def __call__(self) -> datetime:
        return self.now

    def pass_days(self, days: int) -> None:
        self.now += timedelta(days=days)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def kitchen(make_client: MakeClient, clock: Clock) -> TestClient:
    return make_client(clock=clock, timezone="Europe/Madrid")


def pantry(kitchen: TestClient) -> dict[str, dict[str, Any]]:
    """The pantry by food, in the order it is served."""
    return {item["food"]["id"]: item for item in kitchen.get("/api/v1/pantry").json()}


def test_a_kitchen_nobody_described_holds_only_what_every_kitchen_is_assumed_to_have(kitchen: TestClient) -> None:
    items = pantry(kitchen)
    assert set(items) == {"olive-oil", "salt", "black-pepper", "vinegar", "sugar"}
    assert {item["belief"]["standing"] for item in items.values()} == {"assumed"}


def test_what_comes_home_is_in_the_pantry_place_by_place_and_by_name(kitchen: TestClient) -> None:
    for food in ("round-rice", "spinach", "hake", "frozen-peas", "broccoli", "turmeric", "couscous", "coffee"):
        assert kitchen.post(f"/api/v1/pantry/{food}/bought", json={}).status_code == 200

    order = list(pantry(kitchen))
    assert order[:3] == ["broccoli", "spinach", "hake"]  # the fridge: brócoli, espinacas, merluza
    assert order[3] == "frozen-peas"  # then the freezer
    # the cupboards: arroz redondo, café, cúrcuma, cuscús. Accents do not count: cúrcuma goes before cuscús.
    assert order[4:8] == ["round-rice", "coffee", "turmeric", "couscous"]
    # and what every kitchen is assumed to have closes them, by name too
    assert order[8:] == ["olive-oil", "sugar", "black-pepper", "salt", "vinegar"]

    hake = pantry(kitchen)["hake"]
    assert (hake["belief"]["days_left"], hake["hurry"], hake["sureness"]) == (2, True, "sure")
    assert pantry(kitchen)["frozen-peas"]["hurry"] is False


def test_what_was_said_by_mistake_is_taken_back(kitchen: TestClient) -> None:
    change = kitchen.post("/api/v1/pantry/hake/bought", json={"amount": 300}).json()
    assert change["item"]["belief"]["amount"] == 300

    assert kitchen.post(f"/api/v1/events/{change['group_id']}/undo").status_code == 204
    assert "hake" not in pantry(kitchen)
    assert kitchen.post(f"/api/v1/events/{change['group_id']}/undo").status_code == 409
    assert kitchen.post("/api/v1/events/018f0000-0000-7000-8000-000000000000/undo").status_code == 404


def test_the_first_walk_through_the_kitchen_says_what_is_there_by_eye(kitchen: TestClient) -> None:
    change = kitchen.post("/api/v1/pantry/spinach/seen", json={"level": "some"}).json()
    belief = change["item"]["belief"]
    assert (belief["amount"], belief["level"], belief["standing"]) == (300, "some", "seen")
    assert belief["days_left"] == 2  # nobody knows since when: half of its five days
    assert change["item"]["sureness"] == "sure"


def test_a_look_overrides_what_goodfood_had_worked_out(kitchen: TestClient) -> None:
    kitchen.post("/api/v1/pantry/egg/bought", json={"amount": 12})
    assert kitchen.post("/api/v1/pantry/egg/seen", json={"amount": 5}).json()["item"]["belief"]["amount"] == 5
    assert kitchen.post("/api/v1/pantry/egg/seen", json={"level": "none"}).json()["item"]["belief"]["level"] == "none"
    assert "egg" not in pantry(kitchen)


def test_goodfood_grows_less_sure_as_days_pass_without_news(kitchen: TestClient, clock: Clock) -> None:
    kitchen.post("/api/v1/pantry/spinach/bought", json={})
    assert pantry(kitchen)["spinach"]["sureness"] == "sure"
    clock.pass_days(2)
    assert pantry(kitchen)["spinach"]["sureness"] == "likely"
    clock.pass_days(2)
    assert pantry(kitchen)["spinach"]["sureness"] == "doubtful"


def test_food_whose_time_ran_out_is_shown_for_a_week_so_it_can_be_asked_about(
    kitchen: TestClient, clock: Clock
) -> None:
    kitchen.post("/api/v1/pantry/hake/bought", json={})
    clock.pass_days(3)
    lapsed = pantry(kitchen)["hake"]
    assert (lapsed["belief"]["amount"], lapsed["belief"]["lapsed"]) == (0, "2026-12-03")
    clock.pass_days(8)
    assert "hake" not in pantry(kitchen)


def test_food_can_have_come_home_on_an_earlier_day_but_not_on_a_later_one(kitchen: TestClient) -> None:
    earlier = kitchen.post("/api/v1/pantry/spinach/bought", json={"on": "2026-11-29"}).json()
    assert (earlier["item"]["belief"]["since"], earlier["item"]["belief"]["days_left"]) == ("2026-11-29", 3)
    later = kitchen.post("/api/v1/pantry/hake/bought", json={"on": "2026-12-02"})
    assert later.status_code == 422
    assert "hake" not in pantry(kitchen)


def test_what_every_kitchen_has_stays_one_list_by_name_wherever_each_thing_is_kept(kitchen: TestClient) -> None:
    for food in ("round-rice", "hake"):
        kitchen.post(f"/api/v1/pantry/{food}/bought", json={})
    moved = kitchen.post("/api/v1/pantry/salt/moved", json={"place": "fridge"}).json()["item"]
    assert moved["belief"]["place"] == "fridge"

    # the salt in the fridge does not jump ahead of the hake, nor ahead of the oil it is listed with
    assert list(pantry(kitchen)) == ["hake", "round-rice", "olive-oil", "sugar", "black-pepper", "salt", "vinegar"]


def test_the_days_left_do_not_change_the_order(kitchen: TestClient) -> None:
    for food in ("hake", "broccoli"):
        kitchen.post(f"/api/v1/pantry/{food}/bought", json={})

    items = pantry(kitchen)
    assert items["hake"]["belief"]["days_left"] < items["broccoli"]["belief"]["days_left"]
    assert list(items)[:2] == ["broccoli", "hake"]  # brócoli before merluza, though the hake goes off first
    assert items["hake"]["hurry"] is True  # and the row still says it is worth hurrying for


def test_the_freezer_takes_the_hurry_away(kitchen: TestClient) -> None:
    kitchen.post("/api/v1/pantry/hake/bought", json={})
    frozen = kitchen.post("/api/v1/pantry/hake/moved", json={"place": "freezer"}).json()["item"]
    assert (frozen["belief"]["place"], frozen["hurry"]) == ("freezer", False)
    assert frozen["belief"]["days_left"] > 100


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        ("/api/v1/pantry/unicorn/bought", {}, 404),
        ("/api/v1/pantry/unicorn/seen", {"level": "some"}, 404),
        ("/api/v1/pantry/hake/seen", {}, 422),  # neither a level nor an amount
        ("/api/v1/pantry/hake/seen", {"level": "some", "amount": 3}, 422),  # both
        ("/api/v1/pantry/hake/seen", {"level": "heaps"}, 422),
        ("/api/v1/pantry/hake/bought", {"amount": 0}, 422),
        ("/api/v1/pantry/hake/moved", {}, 422),  # no place
        ("/api/v1/pantry/hake/moved", {"place": "garage"}, 422),
    ],
)
def test_what_makes_no_sense_is_refused_and_leaves_no_trace(
    kitchen: TestClient, path: str, body: dict[str, Any], status: int
) -> None:
    before = pantry(kitchen)
    assert kitchen.post(path, json=body).status_code == status
    assert pantry(kitchen) == before


def test_short_lived_food_is_hurried_from_the_start_and_long_lived_food_only_near_its_end(
    kitchen: TestClient, clock: Clock
) -> None:
    for food in ("hake", "leek", "egg", "round-rice"):
        kitchen.post(f"/api/v1/pantry/{food}/bought", json={})
    assert {food: pantry(kitchen)[food]["hurry"] for food in ("hake", "leek", "egg", "round-rice")} == {
        "hake": True,  # two days is all it has
        "leek": False,
        "egg": False,
        "round-rice": False,  # two years ahead
    }
    leek_keeps, egg_keeps = (pantry(kitchen)[food]["food"]["keeps"] for food in ("leek", "egg"))

    clock.pass_days(leek_keeps - 3)
    assert pantry(kitchen)["leek"]["hurry"] is True  # three days left of ten: the last third of its window
    assert pantry(kitchen)["egg"]["hurry"] is False

    clock.pass_days(egg_keeps - 5 - (leek_keeps - 3))
    assert pantry(kitchen)["egg"]["hurry"] is False  # five days left
    clock.pass_days(1)
    assert pantry(kitchen)["egg"]["hurry"] is True  # four: food that keeps for weeks is not rushed sooner
