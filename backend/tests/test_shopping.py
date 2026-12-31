from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from conftest import GUEST, HOST, MakeClient
from goodfood import pantry, shopping, words
from goodfood.catalogue import Catalogue, load_catalogue
from goodfood.recipes import Library, load_library
from goodfood.shopping import ShoppingList, shop_of, to_bring
from goodfood.week import Leaning

MADRID = ZoneInfo("Europe/Madrid")
#: A Tuesday in December, at midday.
NOW = datetime(2026, 12, 1, 12, tzinfo=MADRID)
#: What a kitchen holds when the fresh food is gone.
CUPBOARD = ("macaroni", "canned-tuna", "fried-tomato", "onion", "chickpeas", "cooked-lentils", "basmati-rice")


@pytest.fixture(scope="module")
def foods() -> Catalogue:
    return load_catalogue()


@pytest.fixture(scope="module")
def library(foods: Catalogue) -> Library:
    return load_library(foods)


def see(db: Session, foods: Catalogue, *some: str, now: datetime = NOW, **levels: str) -> None:
    """Somebody looked: there is some of each food named, or the level given for it."""
    for food_id in some:
        pantry.saw(db, foods[food_id], now, level="some")
    for food_id, level in levels.items():
        pantry.saw(db, foods[food_id.replace("_", "-")], now, level=level)  # type: ignore[arg-type]


def only(library: Library, *dishes: str) -> Library:
    """A library with just those dishes, so a test says exactly what the list is made for."""
    return Library([library[dish] for dish in dishes])


def listed(db: Session, foods: Catalogue, library: Library, now: datetime = NOW, **more: Any) -> ShoppingList:
    return shopping.look(db, library, foods, now, MADRID, diners=more.pop("diners", (HOST, GUEST)), **more)


def lines(a_list: ShoppingList) -> dict[str, Any]:
    return {line.key: line for line in a_list.lines}


# What goes on the list.


def test_a_kitchen_nobody_described_gets_no_list_made_for_it(db: Session, foods: Catalogue, library: Library) -> None:
    nothing = listed(db, foods, library)
    assert nothing.pantry_known is False
    assert nothing.dishes == [] and nothing.lines == [] and nothing.worth is False


def test_the_list_is_made_for_dishes_that_bring_fresh_days(db: Session, foods: Catalogue, library: Library) -> None:
    see(db, foods, *CUPBOARD)
    made = listed(db, foods, library)

    # two days of menu at home and a week to shop for: five dishes, and the first four make the fresh days
    assert (made.days, made.fresh_days, len(made.dishes)) == (2, 0, 5)
    assert shopping.fresh_days_wanted(7) == 4
    assert all(dish.lacks for dish in made.dishes)  # a dish the home can already cook needs no trip
    assert all(dish.says.startswith(("Falta ", "Faltan ")) for dish in made.dishes)
    for dish in made.dishes[:4]:
        fresh = [foods[i.food] for i in library[dish.id].version().ingredients if (foods[i.food].keeps or 99) <= 14]
        assert fresh, dish.name
    planned = {dish.name for dish in made.dishes}
    asked_for = [line for line in made.lines if line.why == "dish"]
    assert asked_for and all(set(line.dishes) <= planned and line.dishes for line in asked_for)
    assert made.days_after > made.days
    assert made.days == 2 and made.worth is True and made.says == "Te quedan 2 días de carta. Toca compra."
    assert made.call == "Toca compra."


def test_cupboards_that_hold_out_with_an_empty_fridge_send_the_owner_to_the_greengrocer(
    db: Session, foods: Catalogue, library: Library
) -> None:
    see(db, foods, *CUPBOARD, "soup-noodles", "canned-mussels", "canned-sardines", "olives", "egg", "lemon")
    made = listed(db, foods, library)
    assert made.days > shopping.RUNNING_LOW and made.fresh_days == 0
    assert made.worth is True and made.says == words.nothing_fresh(made.days)
    assert "frutería" in made.says and any(line.shop == "greengrocer" for line in made.lines)
    assert made.call == "Toca frutería."


def test_a_home_that_holds_out_is_told_there_is_no_hurry(db: Session, foods: Catalogue, library: Library) -> None:
    dishes = ("chard-with-egg", "chickpeas-with-spinach", "crisp-cauliflower-with-tahini")
    cupboard = ("macaroni-with-tuna-and-tomato", "quick-stewed-lentils")
    see(db, foods, "chard", "egg", "onion", "spinach", "crushed-tomato", "cauliflower", "tahini", chickpeas="plenty")
    see(db, foods, "macaroni", "canned-tuna", "fried-tomato", "cooked-lentils", "garlic", "paprika", "cumin", "lemon")
    made = listed(db, foods, only(library, *dishes, *cupboard), horizon=5)  # a household that shops for five days

    assert (made.days, made.fresh_days) == (5, 3)  # five dishes for two, three of them from fresh food
    assert made.dishes == [] and made.worth is False and made.says == words.no_hurry(5) and made.call == ""
    assert made.days_after == made.days


def test_a_household_that_shops_for_longer_gets_a_longer_list(db: Session, foods: Catalogue, library: Library) -> None:
    see(db, foods, *CUPBOARD)
    few_days = listed(db, foods, library, horizon=3)
    a_week = listed(db, foods, library, horizon=7)
    assert (len(few_days.dishes), len(a_week.dishes)) == (2, 5)  # two fresh days for three, four of them for seven
    assert len(a_week.lines) > len(few_days.lines) and a_week.days_after > few_days.days_after


def test_a_line_says_how_much_to_bring_and_from_which_shop(db: Session, foods: Catalogue, library: Library) -> None:
    see(db, foods, "chickpeas", "paprika", "cumin", spinach="low")
    made = lines(listed(db, foods, only(library, "hake-in-green-sauce", "chickpeas-with-spinach")))

    assert "chickpeas" not in made and "paprika" not in made  # at home, and enough of it
    assert "olive-oil" not in made and "salt" not in made  # what every kitchen is assumed to have
    assert (made["hake"].shop, made["hake"].amount, made["hake"].reads) == ("supermarket", 400, "400 g")
    # a quarter of a bag of spinach is at home: the rest of what the dish takes, as a greengrocer weighs it
    assert (made["spinach"].shop, made["spinach"].amount, made["spinach"].reads) == ("greengrocer", 300, "300 g")
    # both dishes want garlic, six cloves between them: one head
    assert (made["garlic"].shop, made["garlic"].reads) == ("greengrocer", "1 cabeza")
    assert sorted(made["garlic"].dishes) == ["Garbanzos con espinacas", "Merluza en salsa verde"]
    # a hundred grams of crushed tomato comes as a tin, and two hundred millilitres of stock as a litre
    assert (made["crushed-tomato"].reads, made["vegetable-stock"].reads) == ("400 g", "1 l")
    assert made["frozen-peas"].shop == "supermarket"  # frozen, so not from the greengrocer


@pytest.mark.parametrize(
    ("food", "short", "bring"),
    [
        ("chickpeas", 600, 800),  # tins of 400 g
        ("chickpeas", 0, 400),  # any of it is wanted: one tin
        ("tomato", 1.5, 2),  # loose, by the piece
        ("garlic", 0.2, 1),
        ("spinach", 225, 300),  # loose, to the next hundred grams
        ("carrot", 600, 750),  # and to the next quarter of a kilo when it is more than half a kilo
        ("parsley", 0, 50),  # a bunch
        ("egg", 1, 12),  # a dozen, though it is counted by the piece: it is not sold loose
    ],
)
def test_food_is_bought_in_the_sizes_it_is_sold_in(foods: Catalogue, food: str, short: float, bring: float) -> None:
    assert to_bring(foods[food], short) == bring


def test_what_is_sold_loose_comes_from_the_greengrocer(foods: Catalogue) -> None:
    greengrocer = ("tomato", "onion", "garlic", "potato", "lemon", "apple", "parsley", "spinach")
    supermarket = ("crushed-tomato", "frozen-peas", "egg", "chickpeas", "hake", "bread", "fried-tomato", "olives")
    assert {shop_of(foods[food]) for food in greengrocer} == {"greengrocer"}
    assert {shop_of(foods[food]) for food in supermarket} == {"supermarket"}
    kept_cold = foods.kept({"onion": "fridge"})
    assert shop_of(kept_cold["onion"]) == "greengrocer"  # where a household keeps it does not change where it is sold


def test_what_a_dish_lacks_is_said_as_spanish_says_it(foods: Catalogue) -> None:
    def say(*ids: str) -> str:
        return words.lacks([foods[food] for food in ids])

    assert say("salmon") == "Falta salmón"
    assert say("egg") == "Faltan huevos"  # one thing, spoken of in the plural
    assert say("salmon", "soy-sauce", "spinach") == "Faltan salmón, salsa de soja y espinacas"
    assert say("coffee", "tea") == "Faltan café e infusiones"


def test_amounts_read_as_a_shopping_list_says_them(foods: Catalogue) -> None:
    reads = {
        ("egg", 12): "12",
        ("canned-tuna", 3): "3 latas",
        ("canned-tuna", 1): "1 lata",
        ("garlic", 1): "1 cabeza",
        ("chickpeas", 800): "800 g",
        ("carrot", 1250): "1,25 kg",
        ("milk", 6000): "6 l",
        ("cooking-cream", 200): "200 ml",
        ("corn-tortilla", 12): "12",  # the name already says what they are
        ("hot-dog-bun", 6): "6",
    }
    assert {key: words.to_buy(foods[key[0]], key[1]) for key in reads} == reads


def test_what_the_household_is_running_out_of_goes_on_the_list(db: Session, foods: Catalogue, library: Library) -> None:
    see(db, foods, "chickpeas", "cooked-lentils", coffee="none", breakfast_cereal="low", cucumber="none", salt="none")
    made = lines(listed(db, foods, only(library, "chickpeas-with-spinach")))

    assert (made["coffee"].why, made["coffee"].reason, made["coffee"].reads) == ("restock", "Se ha acabado", "250 g")
    assert (made["breakfast-cereal"].why, made["breakfast-cereal"].reason) == ("restock", "Queda poco")
    assert made["salt"].reason == "Se ha acabado"  # even what is assumed to be there, once somebody says it is not
    assert "cucumber" not in made  # fresh vegetables come home for a dish, not out of habit


def test_food_whose_time_ran_out_is_proposed_without_claiming_it_was_eaten(
    db: Session, foods: Catalogue, library: Library
) -> None:
    pantry.bought(db, foods["yogurt"], NOW - timedelta(days=40), MADRID)
    see(db, foods, "chickpeas", "cooked-lentils")
    made = lines(listed(db, foods, only(library, "chickpeas-with-spinach")))
    assert (made["yogurt"].why, made["yogurt"].reason) == ("restock", "Se le pasó la fecha")


def test_a_jar_is_kept_for_a_guest_nobody_expected(db: Session, foods: Catalogue, library: Library) -> None:
    roast = only(library, "roast-chicken-with-potatoes")
    see(db, foods, "macaroni")
    spare = lines(listed(db, foods, roast))["chickpeas"]
    assert (spare.why, spare.reason, spare.reads, spare.shop) == ("guest", "Por si viene Ana", "400 g", "supermarket")

    see(db, foods, "chickpeas", "cooked-lentils")  # two jars at home: enough
    assert "chickpeas" not in lines(listed(db, foods, roast))


# What the owner does with it.


class Clock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now

    def pass_days(self, days: int) -> None:
        self.now += timedelta(days=days)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def kitchen(make_client: MakeClient, clock: Clock) -> TestClient:
    client = make_client(clock=clock, timezone="Europe/Madrid")
    seen = [{"food_id": food, "level": "some"} for food in CUPBOARD] + [{"food_id": "coffee", "level": "none"}]
    assert client.post("/api/v1/pantry/review", json={"seen": seen}).status_code == 200
    return client


def the_list(kitchen: TestClient) -> dict[str, dict[str, Any]]:
    answer = kitchen.get("/api/v1/shopping")
    assert answer.status_code == 200, answer.text
    return {line["key"]: line for line in answer.json()["lines"]}


def at_home(kitchen: TestClient, food: str) -> float:
    return next((i["belief"]["amount"] for i in kitchen.get("/api/v1/pantry").json() if i["food"]["id"] == food), 0.0)


def test_what_is_ticked_is_at_home_and_stays_in_sight_for_the_day(kitchen: TestClient, clock: Clock) -> None:
    coffee = the_list(kitchen)["coffee"]
    assert (coffee["bought"], coffee["amount"], at_home(kitchen, "coffee")) == (False, 250, 0)

    assert kitchen.put("/api/v1/shopping/foods/coffee/bought", json={"amount": 250}).status_code == 204
    assert at_home(kitchen, "coffee") == 250
    assert (the_list(kitchen)["coffee"]["bought"], the_list(kitchen)["coffee"]["reads"]) == (True, "250 g")
    left = sum(not line["bought"] for line in the_list(kitchen).values())
    assert kitchen.get("/api/v1/shopping").json()["says"] == f"Quedan {left} cosas por coger."  # a trip is under way

    # the phone found its connection again and repeats itself: the coffee does not come home twice
    assert kitchen.put("/api/v1/shopping/foods/coffee/bought", json={"amount": 250}).status_code == 204
    assert at_home(kitchen, "coffee") == 250

    clock.pass_days(1)
    assert "coffee" not in the_list(kitchen)  # yesterday's shopping is not today's list
    assert at_home(kitchen, "coffee") == 250


def test_a_tick_can_be_taken_back(kitchen: TestClient) -> None:
    kitchen.put("/api/v1/shopping/foods/coffee/bought", json={})
    assert kitchen.delete("/api/v1/shopping/foods/coffee/bought").status_code == 204
    assert at_home(kitchen, "coffee") == 0
    assert the_list(kitchen)["coffee"]["bought"] is False
    assert kitchen.delete("/api/v1/shopping/foods/coffee/bought").status_code == 204  # nothing left to take back


def test_the_owner_writes_lines_of_their_own(kitchen: TestClient) -> None:
    line = str(uuid4())
    for _ in range(2):  # sent twice by a page that was not sure it had got through: written once
        added = kitchen.post("/api/v1/shopping/items", json={"id": line, "text": "  papel   de horno "})
        assert added.status_code == 200 and added.json() == {"id": line}
    paper = the_list(kitchen)[f"own:{line}"]
    assert (paper["name"], paper["shop"], paper["why"], paper["bought"]) == ("papel de horno", "other", "own", False)

    assert kitchen.put(f"/api/v1/shopping/items/{line}/bought").status_code == 204
    assert the_list(kitchen)[f"own:{line}"]["bought"] is True
    assert kitchen.delete(f"/api/v1/shopping/items/{line}/bought").status_code == 204
    assert kitchen.delete(f"/api/v1/shopping/items/{line}").status_code == 204
    assert f"own:{line}" not in the_list(kitchen)
    assert kitchen.delete(f"/api/v1/shopping/items/{line}").status_code == 204  # already gone


def test_a_food_the_owner_adds_is_theirs_and_comes_home_when_ticked(kitchen: TestClient, clock: Clock) -> None:
    assert "biscuits" not in the_list(kitchen)
    added = kitchen.post("/api/v1/shopping/items", json={"food_id": "biscuits"}).json()["id"]
    assert kitchen.post("/api/v1/shopping/items", json={"food_id": "biscuits"}).json()["id"] == added  # once is enough
    biscuits = the_list(kitchen)["biscuits"]
    assert (biscuits["why"], biscuits["reads"], biscuits["item_id"]) == ("own", "400 g", added)
    assert biscuits["shop"] == "supermarket"

    assert kitchen.put(f"/api/v1/shopping/items/{added}/bought").status_code == 409  # a food is ticked as a food
    kitchen.put("/api/v1/shopping/foods/biscuits/bought", json={"amount": 400})
    assert at_home(kitchen, "biscuits") == 400 and the_list(kitchen)["biscuits"]["bought"] is True
    clock.pass_days(1)
    assert "biscuits" not in the_list(kitchen)  # bought, so the line is done with


def test_what_the_owner_turns_down_is_not_proposed_until_it_comes_home_again(kitchen: TestClient, clock: Clock) -> None:
    assert the_list(kitchen)["coffee"]["why"] == "restock"
    assert kitchen.put("/api/v1/shopping/foods/coffee/refused").status_code == 204
    clock.pass_days(30)
    assert "coffee" not in the_list(kitchen)  # saying no once is enough

    kitchen.post("/api/v1/pantry/coffee/bought", json={})  # it came home some other way
    kitchen.post("/api/v1/pantry/coffee/seen", json={"level": "none"})  # and ran out again
    assert the_list(kitchen)["coffee"]["why"] == "restock"

    kitchen.put("/api/v1/shopping/foods/coffee/refused")
    assert "coffee" not in the_list(kitchen)
    assert kitchen.delete("/api/v1/shopping/foods/coffee/refused").status_code == 204  # a slip
    assert "coffee" in the_list(kitchen)


def test_a_dish_the_owner_does_not_fancy_gives_way_to_another(kitchen: TestClient, clock: Clock) -> None:
    before = [dish["id"] for dish in kitchen.get("/api/v1/shopping").json()["dishes"]]
    assert kitchen.put(f"/api/v1/shopping/dishes/{before[0]}/refused").status_code == 204
    after = [dish["id"] for dish in kitchen.get("/api/v1/shopping").json()["dishes"]]
    assert before[0] not in after and len(after) == len(before)

    assert kitchen.delete(f"/api/v1/shopping/dishes/{before[0]}/refused").status_code == 204
    assert [dish["id"] for dish in kitchen.get("/api/v1/shopping").json()["dishes"]] == before
    kitchen.put(f"/api/v1/shopping/dishes/{before[0]}/refused")
    clock.pass_days(shopping.TURNED_DOWN_DAYS + 1)
    assert before[0] in [dish["id"] for dish in kitchen.get("/api/v1/shopping").json()["dishes"]]  # tastes come back


@pytest.mark.parametrize(
    ("method", "path", "body", "status"),
    [
        ("put", "/api/v1/shopping/foods/unicorn/bought", {}, 404),
        ("put", "/api/v1/shopping/foods/coffee/bought", {"amount": 0}, 422),
        ("put", "/api/v1/shopping/foods/unicorn/refused", None, 404),
        ("put", "/api/v1/shopping/dishes/unicorn/refused", None, 404),
        ("post", "/api/v1/shopping/items", {}, 422),  # neither a food nor words
        ("post", "/api/v1/shopping/items", {"food_id": "coffee", "text": "café"}, 422),  # both
        ("post", "/api/v1/shopping/items", {"text": "   "}, 422),
        ("post", "/api/v1/shopping/items", {"text": "x" * 81}, 422),
        ("post", "/api/v1/shopping/items", {"food_id": "unicorn"}, 404),
        ("put", f"/api/v1/shopping/items/{uuid4()}/bought", None, 404),
    ],
)
def test_what_does_not_make_sense_is_refused(
    kitchen: TestClient, method: str, path: str, body: dict[str, Any] | None, status: int
) -> None:
    answer = kitchen.request(method, path, json=body)
    assert answer.status_code == status, answer.text


def test_a_planned_dish_says_what_a_row_of_the_menu_says(db: Session, foods: Catalogue, library: Library) -> None:
    see(db, foods, *CUPBOARD)
    for dish in listed(db, foods, library).dishes:
        assert dish.hands_on_min == library[dish.id].version().hands_on
        assert 0 <= dish.have < 1 and dish.lacks  # it lacks something, or it would not be on the list


def test_a_trip_is_planned_for_what_the_week_asks(db: Session, foods: Catalogue, library: Library) -> None:
    see(db, foods, *CUPBOARD)

    def planned(leaning: Leaning | None) -> list[str]:
        return [dish.id for dish in listed(db, foods, library, leaning=leaning).dishes]

    plain = planned(None)
    assert plain.index("salmon-with-soy-and-ginger") > plain.index("chard-with-egg")
    assert "green-curry-with-broccoli" in plain and "bean-and-pumpkin-tacos" not in plain

    fish = planned(Leaning(short={"fish": 0}))
    assert fish.index("salmon-with-soy-and-ginger") < fish.index("chard-with-egg")  # the salmon is sent for sooner
    assert "bean-and-pumpkin-tacos" in planned(Leaning(short={"legumes": 0}))
    assert "green-curry-with-broccoli" not in planned(Leaning(enough_meat=True))  # no more chicken this week


def test_a_dish_more_is_planned_when_the_dishes_share_what_they_are_made_of(
    db: Session, foods: Catalogue, library: Library
) -> None:
    # Three days of menu wanted and one at home. Two dishes would do, if both did not want the one jar of
    # chickpeas the home holds: the list counts again with what it would buy, and plans until the days are there.
    see(db, foods, "chickpeas", "spinach", "crushed-tomato")
    made = listed(db, foods, library, horizon=3)
    assert made.days == 1 and made.days_after >= 3
    assert len(made.dishes) >= 2


def test_the_household_says_how_many_days_it_shops_for(kitchen: TestClient) -> None:
    as_it_starts = kitchen.get("/api/v1/kitchen").json()
    assert (as_it_starts["portions"], as_it_starts["horizon"]) == (1, 7)
    a_week = len(kitchen.get("/api/v1/shopping").json()["dishes"])

    assert kitchen.put("/api/v1/kitchen", json={"horizon": 3}).json() == {**as_it_starts, "horizon": 3}
    assert len(kitchen.get("/api/v1/shopping").json()["dishes"]) < a_week
    assert kitchen.put("/api/v1/kitchen", json={"horizon": 2}).status_code == 422
    assert kitchen.put("/api/v1/kitchen", json={"horizon": 11}).status_code == 422


def test_the_list_is_the_owner_s_alone(make_client: MakeClient) -> None:
    stranger = make_client(signed_in=False)
    assert stranger.get("/api/v1/shopping").status_code == 401
    assert stranger.put("/api/v1/shopping/foods/coffee/bought", json={}).status_code == 401
