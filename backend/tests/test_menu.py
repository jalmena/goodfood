from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from conftest import GUEST, HOST, MakeClient, believed
from goodfood.beliefs import Belief
from goodfood.catalogue import Catalogue, load_catalogue
from goodfood.menu import Menu, Urgent, autonomy, compose
from goodfood.recipes import Library, load_library
from goodfood.week import Leaning

#: A Tuesday in August, when little of what these dishes use is in season, so reasons are easy to tell apart.
SUMMER = date(2026, 8, 4)
WINTER = date(2026, 12, 1)


@pytest.fixture(scope="module")
def foods() -> Catalogue:
    return load_catalogue()


@pytest.fixture(scope="module")
def library(foods: Catalogue) -> Library:
    return load_library(foods)


def at_home(foods: Catalogue, today: date, stock: dict[str, Any]) -> dict[str, Belief]:
    """Beliefs for food somebody has seen at home. A food maps to its amount, or to (amount, days left, days since)."""
    return believed(foods, stock, today)


def the_menu(
    foods: Catalogue,
    library: Library,
    today: date,
    stock: dict[str, Any],
    *,
    guest_eats: bool = False,
    portions: int = 1,
    **more: Any,
) -> Menu:
    """The menu of a home with one guest. `portions` is how many meals the owner cooks at a time."""
    return compose(
        library=library,
        catalogue=foods,
        beliefs=at_home(foods, today, stock),
        today=today,
        diners=more.pop("diners", (HOST, GUEST)),
        eating=[GUEST.id] if guest_eats else [],
        meals=portions,
        **more,
    )


DAL = {"red-lentils": 500, "spinach": 300, "crushed-tomato": 400, "basmati-rice": 1000, "onion": 3, "lemon": 2}
HAKE = {"hake": (400, 2, 0), "vegetable-stock": 1000, "frozen-peas": 1000}
ROAST = {"chicken-thigh": (500, 1, 1), "potato": 2000, "lemon": 2}
#: What a kitchen holds when the fresh food is gone: tins, jars, pasta, rice, eggs and a few onions.
CUPBOARD = {
    "macaroni": 500,
    "soup-noodles": 500,
    "basmati-rice": 1000,
    "chickpeas": 400,
    "cooked-lentils": 400,
    "canned-tuna": 3,
    "canned-sardines": 3,
    "canned-mussels": 3,
    "fried-tomato": 800,
    "olives": 200,
    "cooking-cream": 200,
    "onion": 6,
    "egg": 12,
    "lemon": 2,
}


def test_a_kitchen_nobody_described_has_no_menu_yet(foods: Catalogue, library: Library) -> None:
    empty = the_menu(foods, library, SUMMER, {})
    assert (empty.dishes, empty.pantry_known, empty.days) == ([], False, 0)
    assert empty.guest == "Ana" and empty.sample is False


def test_a_dish_whose_food_is_at_home_is_on_the_menu_whole(foods: Catalogue, library: Library) -> None:
    dal = the_menu(foods, library, SUMMER, DAL).dishes[0]
    assert (dal.id, dal.name, dal.have, dal.missing) == (
        "red-lentil-dal",
        "Dal de lentejas rojas con espinacas",
        1.0,
        [],
    )
    assert (dal.hands_on_min, dal.total_min, dal.vegetarian) == (10, 30, True)
    assert (dal.reason, dal.reason_kind) == ("Nueva para ti", "food")


def test_what_will_spoil_first_goes_to_the_top_and_says_so(foods: Catalogue, library: Library) -> None:
    dishes = the_menu(foods, library, SUMMER, DAL | HAKE | ROAST).dishes
    assert [dish.id for dish in dishes[:2]] == ["roast-chicken-with-potatoes", "hake-in-green-sauce"]
    assert [dish.soon for dish in dishes] == [True, True, False]
    assert dishes[0].reason == "Los contramuslos de pollo aguantan hasta mañana"
    assert dishes[1].reason == "La merluza es de hoy"  # it came home today and has two days
    assert {dish.reason_kind for dish in dishes[:2]} == {"good"}
    # How long it keeps is said on its own as well, for a notice, which has no room for the better news.
    assert dishes[0].urgent == Urgent(days_left=1, says="Los contramuslos de pollo aguantan hasta mañana")
    assert dishes[1].urgent == Urgent(days_left=2, says="La merluza aguanta hasta el jueves")
    assert dishes[2].urgent is None


def test_the_last_day_of_a_food_is_said_plainly(foods: Catalogue, library: Library) -> None:
    stock = ROAST | {"chicken-thigh": (500, 0, 2)}
    assert the_menu(foods, library, SUMMER, stock).dishes[0].reason == "Los contramuslos de pollo no pasan de hoy"
    stock = ROAST | {"chicken-thigh": (500, 2, 3)}
    assert (
        the_menu(foods, library, SUMMER, stock).dishes[0].reason == "Los contramuslos de pollo aguantan hasta el jueves"
    )


def test_a_dish_says_what_it_lacks_and_shows_how_much_of_it_is_there(foods: Catalogue, library: Library) -> None:
    stock = {key: amount for key, amount in DAL.items() if key not in ("spinach", "lemon")}
    dal = the_menu(foods, library, SUMMER, stock).dishes[0]
    assert dal.have == 0.75  # the lentils count for three, each of the other five for one
    assert (dal.reason, dal.reason_kind, dal.soon) == ("Faltan espinacas y limones", "plain", False)
    assert dal.missing == ["espinacas", "limones"]


def _built_on(library: Library, menu: Menu) -> list[str]:
    """The main ingredients of every dish on a menu, one after another."""
    return [
        ingredient.food
        for dish in menu.dishes
        for ingredient in library[dish.id].version().ingredients
        if ingredient.role == "main"
    ]


def test_a_cupboard_with_no_fresh_food_still_makes_a_whole_menu(foods: Catalogue, library: Library) -> None:
    menu = the_menu(foods, library, SUMMER, CUPBOARD)
    assert len(menu.dishes) == 6
    assert [(dish.name, dish.missing) for dish in menu.dishes if dish.have < 1] == []
    assert sum(dish.guest_ready for dish in menu.dishes) >= 2
    assert menu.days >= 3


def test_a_dish_that_only_needs_cooking_goes_before_one_that_needs_a_trip_to_the_shop(
    foods: Catalogue, library: Library
) -> None:
    # The fried rice would be the only dish of its cuisine on this menu, and it lacks its peas and its soy sauce.
    menu = the_menu(foods, library, SUMMER, CUPBOARD)
    assert "Arroz frito con huevo y guisantes" not in [dish.name for dish in menu.dishes]
    assert sum(library[dish.id].family == "spanish" for dish in menu.dishes) > 2  # more than the usual couple


def test_a_short_menu_is_not_built_twice_on_the_same_food(
    foods: Catalogue, library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("goodfood.menu.MOST", 3)
    menu = the_menu(foods, library, SUMMER, CUPBOARD)
    assert len(menu.dishes) == 3
    built_on = _built_on(library, menu)
    assert len(built_on) == len(set(built_on)), built_on  # with one tin of chickpeas, one dish that needs it


def test_a_dish_that_is_mostly_missing_only_fills_a_short_menu(foods: Catalogue, library: Library) -> None:
    short = the_menu(foods, library, SUMMER, {"basmati-rice": 1000})
    assert 0 < len(short.dishes) <= 3 and all(dish.have < 0.5 for dish in short.dishes)

    full = the_menu(foods, library, SUMMER, DAL | HAKE | ROAST | {"chickpeas": 800})
    assert all(dish.have >= 0.5 and len(dish.missing) <= 2 for dish in full.dishes)


def test_a_dish_is_not_on_offer_without_one_of_its_main_ingredients(foods: Catalogue, library: Library) -> None:
    """Cauliflower with chickpeas and tahini, with the chickpeas, the tahini and the lemon but no cauliflower."""
    stock = DAL | {"chickpeas": 800, "tahini": 300, "lemon": 2, "spinach": 600, "crushed-tomato": 800, "artichoke": 6}
    stock |= {"egg": 12}
    offered = [dish.id for dish in the_menu(foods, library, SUMMER, stock).dishes]
    assert len(offered) >= 3 and "crisp-cauliflower-with-tahini" not in offered

    with_it = [dish.id for dish in the_menu(foods, library, SUMMER, stock | {"cauliflower": 1}).dishes]
    assert "crisp-cauliflower-with-tahini" in with_it


def test_what_is_in_season_is_a_reason(foods: Catalogue, library: Library) -> None:
    dal = the_menu(foods, library, WINTER, DAL).dishes[0]
    assert (dal.reason, dal.reason_kind) == ("Es temporada de espinacas", "good")


def test_when_the_guest_eats_every_dish_is_vegetarian_and_is_weighed_for_two(
    foods: Catalogue, library: Library
) -> None:
    alone = the_menu(foods, library, SUMMER, HAKE | {"white-beans": 400})
    assert alone.dishes[0].name == "Merluza en salsa verde"

    together = the_menu(foods, library, SUMMER, HAKE | {"white-beans": 400}, guest_eats=True)
    assert together.guest_eats and all(dish.vegetarian for dish in together.dishes)
    beans = next(dish for dish in together.dishes if dish.id == "hake-in-green-sauce")
    assert (beans.name, beans.have) == ("Alubias blancas en salsa verde", 1.0)

    one_jar_short = the_menu(foods, library, SUMMER, HAKE | {"white-beans": 200}, guest_eats=True)
    assert next(dish for dish in one_jar_short.dishes if dish.id == "hake-in-green-sauce").have < 1


def test_the_menu_weighs_a_dish_for_what_the_household_cooks_and_one_more_with_the_guest(
    foods: Catalogue, library: Library
) -> None:
    stock = {**DAL, "red-lentils": 100}  # lentils for one portion of dal and a little more: not for two
    alone = next(dish for dish in the_menu(foods, library, SUMMER, stock).dishes if dish.id == "red-lentil-dal")
    assert alone.have == 1 and the_menu(foods, library, SUMMER, stock).portions == 1

    for_two = the_menu(foods, library, SUMMER, stock, portions=2)
    assert for_two.portions == 2
    assert next(dish for dish in for_two.dishes if dish.id == "red-lentil-dal").missing == ["lentejas rojas"]

    with_the_guest = the_menu(foods, library, SUMMER, stock, guest_eats=True)
    assert with_the_guest.portions == 2  # the cook's one, and one more
    assert the_menu(foods, library, SUMMER, stock, portions=2, guest_eats=True).portions == 3


def test_a_dish_already_cooked_says_how_it_adapts_to_the_guest_and_steps_back_for_a_few_days(
    foods: Catalogue, library: Library
) -> None:
    stock = {"chicken-breast": (300, 200, 5), "broccoli": 1, "coconut-milk": 800, "green-curry-paste": 100}
    stock |= {"basmati-rice": 1000, "tofu": 250} | DAL  # the chicken is in no hurry, to see the other reasons
    known = the_menu(foods, library, SUMMER, stock, cooked={"green-curry-with-broccoli": SUMMER - timedelta(days=20)})
    curry = next(dish for dish in known.dishes if dish.id == "green-curry-with-broccoli")
    assert curry.reason == "Con tofu firme si viene Ana"

    fresh = the_menu(foods, library, SUMMER, stock)
    again = the_menu(foods, library, SUMMER, stock, cooked={"green-curry-with-broccoli": SUMMER - timedelta(days=1)})
    position = [dish.id for dish in again.dishes].index("green-curry-with-broccoli")
    assert position > [dish.id for dish in fresh.dishes].index("green-curry-with-broccoli")


def test_the_menu_keeps_dishes_that_could_feed_a_vegetarian_guest(foods: Catalogue, library: Library) -> None:
    """Five dishes of meat and fish that will not wait fill the menu, and none of them works without its meat."""
    meat_and_fish = HAKE | ROAST | {"salmon": (300, 2, 0), "spinach": 150, "soy-sauce": 150, "basmati-rice": 1000}
    meat_and_fish |= {"chicken-breast": (600, 2, 0), "broccoli": 1, "coconut-milk": 800, "green-curry-paste": 100}
    meat_and_fish |= {"red-pepper": 2, "green-pepper": 4, "onion": 4, "wheat-tortilla": 8, "lime": 3}
    without = the_menu(foods, library, SUMMER, meat_and_fish).dishes
    assert sum(dish.soon for dish in without) == 5 and not any(dish.guest_ready for dish in without)

    vegetarian = {"artichoke": 12, "egg": 12, "red-lentils": 500, "crushed-tomato": 800, "spinach": 600}
    dishes = the_menu(foods, library, SUMMER, meat_and_fish | vegetarian).dishes
    assert sum(dish.soon for dish in dishes) == 5  # nothing that will spoil was hidden to make room
    assert sum(dish.guest_ready for dish in dishes) >= 2


def test_a_dish_with_meat_is_ready_for_the_guest_when_its_vegetarian_version_is_at_home_for_two(
    foods: Catalogue, library: Library
) -> None:
    alone = the_menu(foods, library, SUMMER, ROAST).dishes[0]
    assert (alone.id, alone.vegetarian, alone.guest_ready) == ("roast-chicken-with-potatoes", False, False)
    with_chickpeas = the_menu(foods, library, SUMMER, ROAST | {"chickpeas": 400}).dishes[0]
    assert (with_chickpeas.id, with_chickpeas.guest_ready) == ("roast-chicken-with-potatoes", True)


def test_the_kitchen_decides_which_dishes_are_possible(foods: Catalogue, library: Library) -> None:
    stock = ROAST | DAL
    assert "roast-chicken-with-potatoes" in [dish.id for dish in the_menu(foods, library, SUMMER, stock).dishes]
    hob_only = [dish.id for dish in the_menu(foods, library, SUMMER, stock, kitchen=frozenset({"hob"})).dishes]
    assert hob_only[0] == "red-lentil-dal" and "roast-chicken-with-potatoes" not in hob_only


def test_the_season_line_names_what_has_the_shortest_season_first(foods: Catalogue, library: Library) -> None:
    assert the_menu(foods, library, SUMMER, DAL).season == ["judías verdes", "pera", "acelgas"]
    assert len(the_menu(foods, library, WINTER, DAL).season) == 4


def test_the_home_holds_as_many_days_as_meals_can_be_cooked_from_it(foods: Catalogue, library: Library) -> None:
    dishes = [recipe for recipe in library if recipe.meal == "main"]
    assert autonomy(dishes, foods, {}) == (0, 0, 0)

    two_dals = at_home(
        foods,
        SUMMER,
        {"red-lentils": 160, "spinach": 150, "crushed-tomato": 200} | {"basmati-rice": 150, "onion": 1, "lemon": 0.5},
    )
    assert autonomy(dishes, foods, two_dals) == (1, 1, 0)  # two portions, two meals, one day, and it needs fresh food

    plenty = at_home(foods, SUMMER, DAL | {"potato": 2000, "lemon": 4})
    plenty |= at_home(foods, SUMMER, {"chicken-thigh": (1000, 200, 10)})
    plenty["chicken-thigh"] = plenty["chicken-thigh"].model_copy(update={"place": "freezer"})
    assert autonomy(dishes, foods, plenty) == (2, 1, 1)  # no dish counts more than twice; the chicken is frozen


# Over the API, with a clock.

# What the week asks of the next dishes.

PULSES = {"chickpea-curry-with-rice", "quick-stewed-lentils", "rice-with-lentils-and-onion"}


def test_a_dish_that_brings_what_the_week_lacks_goes_first_and_says_so(foods: Catalogue, library: Library) -> None:
    plain = the_menu(foods, library, SUMMER, CUPBOARD).dishes
    assert not any(dish.reason.startswith("Esta semana") for dish in plain)

    asked = the_menu(foods, library, SUMMER, CUPBOARD, leaning=Leaning(short={"legumes": 0})).dishes
    assert {dish.id for dish in asked[:3]} == PULSES
    assert (asked[0].reason, asked[0].reason_kind) == ("Esta semana no he visto legumbres", "good")
    assert [dish.reason for dish in asked[1:]] == ["Nueva para ti"] * 5  # it is said once


def test_each_thing_the_week_lacks_is_said_by_one_dish_that_brings_it(foods: Catalogue, library: Library) -> None:
    asked = the_menu(foods, library, SUMMER, CUPBOARD, leaning=Leaning(short={"legumes": 0, "fish": 1})).dishes
    assert {dish.id: dish.reason for dish in asked if dish.reason.startswith("Esta semana")} == {
        "chickpea-salad-with-sardines": "Esta semana no he visto legumbres",  # it brings both, and goes first
        "macaroni-with-tuna-and-tomato": "Esta semana solo he visto 1 ración de pescado",
    }
    assert asked[0].id == "chickpea-salad-with-sardines"


def test_food_about_to_spoil_is_said_before_what_the_week_lacks(foods: Catalogue, library: Library) -> None:
    stock = CUPBOARD | {"spinach": (300, 1, 1), "crushed-tomato": 400}
    first, second, *_ = the_menu(foods, library, SUMMER, stock, leaning=Leaning(short={"legumes": 0})).dishes
    assert (first.id, first.reason) == ("chickpeas-with-spinach", "Las espinacas aguantan hasta mañana")
    assert second.id in PULSES and second.reason == "Esta semana no he visto legumbres"


def test_a_week_that_has_had_its_meat_lets_the_meat_wait(foods: Catalogue, library: Library) -> None:
    stock = CUPBOARD | {"chicken-thigh": (500, 5, 1), "potato": 2000}
    # The cook knows every dish but the chicken, so the chicken is what the menu would open with.
    known = {recipe.id: SUMMER - timedelta(days=30) for recipe in library if recipe.id != "roast-chicken-with-potatoes"}
    assert the_menu(foods, library, SUMMER, stock, cooked=known).dishes[0].id == "roast-chicken-with-potatoes"
    held = the_menu(foods, library, SUMMER, stock, cooked=known, leaning=Leaning(enough_meat=True)).dishes
    assert held[-1].id == "roast-chicken-with-potatoes"  # still on offer: the chicken is at home


def test_what_the_owner_is_after_is_asked_of_every_dish(foods: Catalogue, library: Library) -> None:
    dishes = the_menu(foods, library, SUMMER, CUPBOARD, leaning=Leaning(each="protein")).dishes
    assert dishes[-1].id == "cuban-style-rice-with-egg"  # the one dish here that stops short of 20 g of protein
    assert not any(dish.reason.startswith("Esta semana") for dish in dishes)  # a nudge, with nothing to say


MADRID = ZoneInfo("Europe/Madrid")


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 1, 12, tzinfo=MADRID)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def kitchen(make_client: MakeClient, clock: Clock) -> TestClient:
    return make_client(clock=clock, timezone="Europe/Madrid", sample_guest="Ana")


def test_the_menu_follows_the_pantry_and_the_days(kitchen: TestClient, clock: Clock) -> None:
    assert kitchen.get("/api/v1/menu").json()["pantry_known"] is False

    for food in ("chicken-thigh", "potato", "lemon"):
        kitchen.post(f"/api/v1/pantry/{food}/bought", json={})
    today = kitchen.get("/api/v1/menu").json()
    assert (today["day"], today["pantry_known"]) == ("2026-12-01", True)
    roast = today["dishes"][0]
    assert (roast["id"], roast["soon"], roast["reason"]) == (
        "roast-chicken-with-potatoes",
        True,
        "Los contramuslos de pollo son de hoy",
    )

    clock.now += timedelta(days=1)
    assert (
        kitchen.get("/api/v1/menu").json()["dishes"][0]["reason"] == "Los contramuslos de pollo aguantan hasta mañana"
    )

    clock.now += timedelta(days=2)
    gone = kitchen.get("/api/v1/menu").json()["dishes"][0]
    assert (gone["soon"], gone["reason"]) == (False, "Faltan contramuslos de pollo")

    with_guest = kitchen.get("/api/v1/menu", params={"guest": "true"}).json()
    assert with_guest["guest_eats"] is True and all(dish["vegetarian"] for dish in with_guest["dishes"])
