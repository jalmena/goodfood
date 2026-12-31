"""What the owner says about a dish after cooking it, and what goodfood does with what it hears."""

from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from conftest import HOST, Clock, MakeClient, believed
from goodfood.catalogue import Catalogue, load_catalogue
from goodfood.menu import compose
from goodfood.recipes import Library, load_library
from goodfood.verdicts import RESTS, Liked

MADRID = ZoneInfo("Europe/Madrid")
#: One in the afternoon: lunch is just cooked.
LUNCH = datetime(2026, 12, 1, 13, 0, tzinfo=MADRID)
TUNA = "macaroni-with-tuna-and-tomato"
ROAST = "roast-chicken-with-potatoes"
#: A Tuesday in August, when little is in season, so a dish's reason is easy to tell.
SUMMER = date(2026, 8, 4)
STOCK = {"macaroni": 500, "canned-tuna": 4, "fried-tomato": 800, "onion": 4}


@pytest.fixture(scope="module")
def foods() -> Catalogue:
    return load_catalogue()


@pytest.fixture(scope="module")
def library(foods: Catalogue) -> Library:
    return load_library(foods)


@pytest.fixture
def clock() -> Clock:
    return Clock(LUNCH)


@pytest.fixture
def home(make_client: MakeClient, clock: Clock) -> TestClient:
    """A home with what the macaroni take, and a chicken to roast."""
    home = make_client(clock=clock, timezone="Europe/Madrid")
    seen = [{"food_id": food, "level": "plenty"} for food in (*STOCK, "chicken-thigh", "potato", "lemon")]
    assert home.post("/api/v1/pantry/review", json={"seen": seen}).status_code == 200
    return home


def cook(home: TestClient, dish: str = TUNA) -> dict[str, Any]:
    made = home.post(f"/api/v1/dishes/{dish}/cooked", json={})
    assert made.status_code == 200, made.text
    cooked: dict[str, Any] = made.json()
    return cooked


def say(home: TestClient, group: str, **told: Any) -> dict[str, Any]:
    heard = home.put(f"/api/v1/verdicts/{group}", json=told)
    assert heard.status_code == 200, heard.text
    kept: dict[str, Any] = heard.json()
    return kept


def menu(home: TestClient) -> dict[str, Any]:
    read: dict[str, Any] = home.get("/api/v1/menu").json()
    return read


def offered(home: TestClient) -> dict[str, dict[str, Any]]:
    return {dish["id"]: dish for dish in menu(home)["dishes"]}


def the_menu(foods: Catalogue, library: Library, **more: Any) -> dict[str, Any]:
    made = compose(
        library=library, catalogue=foods, beliefs=believed(foods, STOCK, SUMMER), today=SUMMER, diners=[HOST], **more
    )
    return {dish.id: dish for dish in made.dishes}


# The moment a dish is cooked.


def test_cooking_says_what_the_dish_took_and_what_may_be_said_of_it(home: TestClient) -> None:
    made = cook(home)
    took = {one["food_id"]: one for one in made["used"]}
    assert {"macaroni", "canned-tuna"} <= set(took)
    assert took["macaroni"]["name"] == "macarrones"
    assert all(one["left"] in ("low", "some", "plenty") for one in made["used"])  # what is gone needs no asking
    assert len(made["used"]) <= 6
    assert made["remarks"] == ["longer", "little", "plenty"]  # nothing in it goes in the oven

    assert cook(home, ROAST)["remarks"] == ["longer", "underdone", "little", "plenty"]


def test_what_the_owner_says_is_kept_with_the_cooking(home: TestClient) -> None:
    group = cook(home)["group_id"]
    assert say(home, group, liking="again") == {"group_id": group, "recipe_id": TUNA, "liking": "again", "remarks": []}

    # Each thing is said by itself, a tap at a time, and what is not mentioned stays as it was.
    assert say(home, group, remarks=["longer"])["liking"] == "again"
    assert say(home, group, liking="fine")["remarks"] == ["longer"]
    assert say(home, group, remarks=[])["remarks"] == []


@pytest.mark.parametrize("wrong", [{"liking": "superb"}, {"remarks": ["salty"]}, {"remarks": ["longer", "longer"]}])
def test_a_verdict_that_makes_no_sense_is_refused(home: TestClient, wrong: dict[str, Any]) -> None:
    group = cook(home)["group_id"]
    assert home.put(f"/api/v1/verdicts/{group}", json=wrong).status_code == 422


def test_a_verdict_is_about_a_cooking_that_counts(home: TestClient) -> None:
    nothing = "018f4e6a-0000-7000-8000-000000000000"
    assert home.put(f"/api/v1/verdicts/{nothing}", json={"liking": "fine"}).status_code == 404

    group = cook(home)["group_id"]
    assert home.post(f"/api/v1/events/{group}/undo", json={}).status_code in (200, 204)
    assert home.put(f"/api/v1/verdicts/{group}", json={"liking": "fine"}).status_code == 404


def test_saying_how_it_went_needs_the_account(home: TestClient, make_client: MakeClient) -> None:
    group = cook(home)["group_id"]
    stranger = make_client(signed_in=False)
    assert stranger.put(f"/api/v1/verdicts/{group}", json={"liking": "fine"}).status_code == 401


# What the menu does with it.


def test_a_dish_worth_repeating_comes_back_sooner_and_says_so(foods: Catalogue, library: Library) -> None:
    last_week = SUMMER - timedelta(days=9)
    plain = the_menu(foods, library, cooked={TUNA: last_week})[TUNA]
    assert (plain.reason, plain.reason_kind) == ("Ya la conoces", "plain")

    liked = the_menu(foods, library, cooked={TUNA: last_week}, liked={TUNA: Liked("again", last_week)})
    assert (liked[TUNA].reason, liked[TUNA].reason_kind) == ("Te gustó la última vez", "food")
    assert list(liked).index(TUNA) <= list(the_menu(foods, library, cooked={TUNA: last_week})).index(TUNA)

    fine = the_menu(foods, library, cooked={TUNA: last_week}, liked={TUNA: Liked("fine", last_week)})[TUNA]
    assert fine.reason == "Ya la conoces"  # "fine" is no reason to say anything


def test_a_dish_that_did_not_convince_stays_off_the_menu_for_a_while(foods: Catalogue, library: Library) -> None:
    assert TUNA in the_menu(foods, library)

    recently = SUMMER - timedelta(days=RESTS - 1)
    resting = the_menu(foods, library, cooked={TUNA: recently}, liked={TUNA: Liked("no", recently)})
    assert TUNA not in resting

    long_ago = SUMMER - timedelta(days=RESTS)
    assert TUNA in the_menu(foods, library, cooked={TUNA: long_ago}, liked={TUNA: Liked("no", long_ago)})


def test_the_home_says_it_on_its_own_menu_and_shopping_list(home: TestClient, clock: Clock) -> None:
    group = cook(home)["group_id"]
    say(home, group, liking="again")
    clock.now = LUNCH + timedelta(days=9)
    assert offered(home)[TUNA]["reason"] == "Te gustó la última vez"

    say(home, group, liking="no")
    assert TUNA not in offered(home)
    assert TUNA not in {dish["id"] for dish in home.get("/api/v1/shopping").json()["dishes"]}

    clock.now = LUNCH + timedelta(days=RESTS + 1)
    assert home.get(f"/api/v1/dishes/{TUNA}").status_code == 200  # it can always be opened by whoever looks for it


def test_taking_a_cooking_back_takes_what_was_said_with_it(home: TestClient, clock: Clock) -> None:
    group = cook(home)["group_id"]
    say(home, group, liking="no", remarks=["longer"])
    clock.now = LUNCH + timedelta(days=9)
    assert TUNA not in offered(home)

    assert home.post(f"/api/v1/events/{group}/undo", json={}).status_code in (200, 204)
    assert TUNA in offered(home)
    assert home.get(f"/api/v1/dishes/{TUNA}").json()["last_time"] is None


def test_the_week_shows_what_was_said_of_each_dish_so_it_can_be_said_again(home: TestClient) -> None:
    group = cook(home)["group_id"]
    assert [meal["liking"] for meal in home.get("/api/v1/week").json()["meals"]] == [None]

    say(home, group, liking="no")
    assert [meal["liking"] for meal in home.get("/api/v1/week").json()["meals"]] == ["no"]
    home.post("/api/v1/week/meals", json={"plate": "paella"})
    seen = home.get("/api/v1/week").json()["meals"]
    assert sorted(str(meal["liking"]) for meal in seen) == ["None", "no"]  # a meal eaten out has no verdict


# Asking once more, after the meal.


def test_the_menu_asks_once_more_how_it_was_and_then_forgets(home: TestClient, clock: Clock) -> None:
    group = cook(home)["group_id"]
    assert menu(home)["ask"] is None  # nobody has eaten yet

    clock.now = LUNCH + timedelta(minutes=45)
    assert menu(home)["ask"] == {"group_id": group, "dish_id": TUNA, "name": "Macarrones con atún y tomate"}

    say(home, group, liking="fine")
    assert menu(home)["ask"] is None


def test_the_menu_stops_asking_when_told_to_or_when_a_day_has_gone(home: TestClient, clock: Clock) -> None:
    first = cook(home)["group_id"]
    clock.now = LUNCH + timedelta(hours=2)
    assert menu(home)["ask"]["group_id"] == first
    assert say(home, first, passed=True)["liking"] is None
    assert menu(home)["ask"] is None

    second = cook(home, ROAST)["group_id"]
    clock.now = LUNCH + timedelta(hours=4)
    assert menu(home)["ask"]["group_id"] == second  # the last thing cooked is the one worth a question
    clock.now = LUNCH + timedelta(hours=2 + 37)
    assert menu(home)["ask"] is None


def test_what_was_said_in_the_moment_is_not_asked_again(home: TestClient, clock: Clock) -> None:
    group = cook(home)["group_id"]
    say(home, group, liking="again")
    clock.now = LUNCH + timedelta(hours=1)
    assert menu(home)["ask"] is None


# The next time the dish is opened.


def test_the_dish_remembers_what_was_said_the_last_time(home: TestClient, clock: Clock) -> None:
    assert home.get(f"/api/v1/dishes/{TUNA}").json()["last_time"] is None

    group = cook(home)["group_id"]
    assert home.get(f"/api/v1/dishes/{TUNA}").json()["last_time"] is None  # cooked, and nothing said of it

    say(home, group, remarks=["longer", "plenty"])
    said = home.get(f"/api/v1/dishes/{TUNA}").json()["last_time"]
    assert said == "La última vez te llevó más tiempo del que digo y sobró."

    say(home, group, liking="again")
    said = home.get(f"/api/v1/dishes/{TUNA}").json()["last_time"]
    assert said == "La última vez fue para repetir. Te llevó más tiempo del que digo y sobró."

    clock.now = LUNCH + timedelta(days=3)
    again = cook(home)["group_id"]
    say(home, again, liking="no", remarks=[])
    assert home.get(f"/api/v1/dishes/{TUNA}").json()["last_time"] == "La última vez no te convenció."
