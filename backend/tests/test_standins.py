from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from conftest import MakeClient
from goodfood.beliefs import Belief
from goodfood.carta import Carta, autonomy, compose
from goodfood.catalogue import Catalogue, load_catalogue
from goodfood.recipes import Ingredient, Library, load_library
from goodfood.standins import StandIns, allowed, check_recipes, cover, load_stand_ins

MADRID = ZoneInfo("Europe/Madrid")
#: A Tuesday in August, when little is in season, so a dish's reason is easy to tell.
SUMMER = date(2026, 8, 4)


@pytest.fixture(scope="module")
def foods() -> Catalogue:
    return load_catalogue()


@pytest.fixture(scope="module")
def library(foods: Catalogue) -> Library:
    return load_library(foods)


@pytest.fixture(scope="module")
def stand_ins(foods: Catalogue) -> StandIns:
    return load_stand_ins(foods)


# What is written down.


def test_the_stand_ins_that_ship_are_right_and_the_recipes_agree_with_them(
    foods: Catalogue, library: Library, stand_ins: StandIns
) -> None:
    assert len(stand_ins) >= 30
    check_recipes(library, stand_ins)
    for one in stand_ins:
        assert one.says.endswith(".") and len(one.says) < 160, (one.wanted, one.use)


def test_foods_that_are_alike_stand_in_for_one_another_and_plain_pasta_for_all_of_them(stand_ins: StandIns) -> None:
    assert {one.use for one in stand_ins.of("macaroni")} == {"fusilli", "spaghetti", "pasta"}
    assert {one.grade for one in stand_ins.of("fusilli")} == {"same"}
    assert stand_ins.of("pasta") == []  # nobody asks for it any more, so nothing needs to stand in for it


@pytest.mark.parametrize(
    ("written", "why"),
    [
        ('for = "garlic"\nuse = "unicorn"', "'unicorn' is not in the catalogue"),
        ('for = "garlic"\nuse = "garlic"', "cannot stand in for itself"),
        ('for = "pasta"\nuse = "macaroni"', "no recipe asks for 'pasta' any more"),
        ('for = "chickpeas"\nuse = "chicken-breast"', "would put meat or fish"),
        ('for = "garlic"\nuse = "garlic-powder"\nratio = 0', "ratio"),
    ],
)
def test_a_stand_in_with_a_mistake_is_refused_and_says_why(
    foods: Catalogue, tmp_path: Path, written: str, why: str
) -> None:
    fields = {"grade": '"close"', "ratio": "1.0", "says": '"Así."'}
    extra = "\n".join(f"{key} = {value}" for key, value in fields.items() if f"{key} =" not in written)
    path = tmp_path / "stand-ins.toml"
    path.write_text(f"[[stand-in]]\n{written}\n{extra}\n", encoding="utf-8")
    with pytest.raises(ValueError, match=why):
        load_stand_ins(foods, path)


def test_a_stand_in_written_twice_is_refused(foods: Catalogue, tmp_path: Path) -> None:
    one = '[[stand-in]]\nfor = "garlic"\nuse = "garlic-powder"\ngrade = "close"\nratio = 0.15\nsays = "Así."\n'
    path = tmp_path / "stand-ins.toml"
    path.write_text(one + one, encoding="utf-8")
    with pytest.raises(ValueError, match="listed twice"):
        load_stand_ins(foods, path)


def test_a_recipe_cannot_accept_a_stand_in_nobody_wrote_down(foods: Catalogue, stand_ins: StandIns) -> None:
    recipe = load_library(foods)["egg-fried-rice"]
    rice = recipe.ingredients[0].model_copy(update={"accepts": ("couscous",)})
    odd = recipe.model_copy(update={"ingredients": (rice, *recipe.ingredients[1:])})
    with pytest.raises(ValueError, match="'couscous' is not written down as a stand-in for 'basmati-rice'"):
        check_recipes([odd], stand_ins)


# What a recipe takes.


def ingredient(food: str, amount: float | None = None, unit: str | None = None, **more: Any) -> Ingredient:
    text = None if amount is not None else "una pizca"
    return Ingredient(food=food, amount=amount, unit=unit, text=text, **more)  # type: ignore[arg-type]


def test_the_recipe_has_the_last_word_on_what_stands_in(stand_ins: StandIns) -> None:
    def taken(one: Ingredient) -> list[str]:
        return [stand_in.use for stand_in in allowed(one, stand_ins)]

    assert taken(ingredient("crushed-tomato", 200, "g")) == ["fried-tomato", "tomato"]  # it goes with the dish
    assert taken(ingredient("garlic", 10, "g", role="seasoning")) == ["garlic-powder"]
    assert taken(ingredient("basmati-rice", 150, "g", role="main")) == []  # it would change what the dish is
    assert taken(ingredient("basmati-rice", 150, "g", role="main", accepts=("round-rice",))) == ["round-rice"]
    assert taken(ingredient("macaroni", 200, "g", role="main")) == ["fusilli", "spaghetti", "pasta"]  # the same dish
    assert taken(ingredient("garlic", 10, "g", role="seasoning", exact=True)) == []
    with pytest.raises(ValueError, match="exact takes no stand-in"):
        ingredient("garlic", 10, "g", exact=True, accepts=("garlic-powder",))


def test_a_stand_in_covers_what_is_short_by_its_weight(foods: Catalogue, stand_ins: StandIns) -> None:
    tomato = ingredient("crushed-tomato", 200, "g")

    enough = cover(tomato, foods["crushed-tomato"], 200, foods, {"crushed-tomato": 400, "fried-tomato": 400}, stand_ins)
    assert (enough.own, enough.whole, enough.taken) == (1.0, True, ())  # the food itself: nothing stands in

    fried = cover(tomato, foods["crushed-tomato"], 200, foods, {"crushed-tomato": 50, "fried-tomato": 400}, stand_ins)
    assert (fried.own, fried.whole) == (0.25, True)
    assert [(taken.food.id, taken.amount) for taken in fried.taken] == [("fried-tomato", 150)]

    # one fresh tomato weighs 150 g, and it takes a quarter more of fresh than of crushed: not enough for 200 g
    fresh = cover(tomato, foods["crushed-tomato"], 200, foods, {"tomato": 1}, stand_ins)
    assert fresh.whole is False and fresh.share == pytest.approx(0.6)
    assert fresh.taken[0].amount == pytest.approx(1.0)

    lime = cover(ingredient("lemon", 0.5, "piece"), foods["lemon"], 0.5, foods, {"lime": 3}, stand_ins)
    assert lime.whole and lime.taken[0].amount == pytest.approx(1.0, abs=0.01)  # a lime for half a lemon

    pinch = cover(
        ingredient("hot-paprika", role="seasoning"), foods["hot-paprika"], None, foods, {"chilli-flakes": 5}, stand_ins
    )
    assert pinch.whole and pinch.taken[0].amount is None  # what nobody measures is not measured in its stand-in
    assert cover(tomato, foods["crushed-tomato"], 200, foods, {"fried-tomato": 400}, None).share == 0  # none known


def test_what_a_dish_uses_itself_does_not_also_stand_in(foods: Catalogue, stand_ins: StandIns) -> None:
    tomato = ingredient("crushed-tomato", 200, "g")
    spare = cover(tomato, foods["crushed-tomato"], 200, foods, {"fried-tomato": 300}, stand_ins, {"fried-tomato": 200})
    assert spare.whole is False and spare.share == pytest.approx(0.5)  # 100 g of the 300 are free


# On the carta.


def at_home(foods: Catalogue, stock: dict[str, Any], today: date = SUMMER) -> dict[str, Belief]:
    """Beliefs for food seen at home. A food maps to its amount, or to (amount, days left)."""
    beliefs = {}
    for food_id, said in stock.items():
        amount, left = said if isinstance(said, tuple) else (said, foods[food_id].keeps)
        beliefs[food_id] = Belief(
            food_id=food_id,
            amount=amount,
            level="some",
            confidence=1.0,
            place=foods[food_id].place,
            until=today + timedelta(days=left) if left is not None else None,
            days_left=left,
            standing="seen",
        )
    return beliefs


def carta(foods: Catalogue, library: Library, stand_ins: StandIns | None, stock: dict[str, Any]) -> Carta:
    return compose(
        library=library, catalogue=foods, beliefs=at_home(foods, stock), today=SUMMER, guest="Ana", stand_ins=stand_ins
    )


def dish(menu: Carta, dish_id: str) -> Any:
    return next(one for one in menu.dishes if one.id == dish_id)


def test_a_dish_is_at_home_when_what_stands_in_for_its_food_is_and_says_so(
    foods: Catalogue, library: Library, stand_ins: StandIns
) -> None:
    stock = {"chickpeas": 400, "spinach": 300, "fried-tomato": 400}
    as_written = dish(carta(foods, library, None, stock), "chickpeas-with-spinach")
    assert (as_written.have, as_written.missing) == (0.8, ["tomate triturado"])

    with_what_there_is = dish(carta(foods, library, stand_ins, stock), "chickpeas-with-spinach")
    assert (with_what_there_is.have, with_what_there_is.missing) == (1, [])
    assert with_what_there_is.reason == "Con tomate frito en lugar de tomate triturado"

    both = {"chickpeas": 400, "chard": 500, "fried-tomato": 400}
    assert dish(carta(foods, library, stand_ins, both), "chickpeas-with-spinach").reason == (
        "Con acelgas en lugar de espinacas y 1 cambio más"
    )


def test_what_would_spoil_is_still_the_reason_and_the_change_is_added_to_it(
    foods: Catalogue, library: Library, stand_ins: StandIns
) -> None:
    stock = {"chickpeas": 400, "chard": (500, 1), "crushed-tomato": 400}
    hurried = dish(carta(foods, library, stand_ins, stock), "chickpeas-with-spinach")
    assert hurried.soon is True  # the chard that stands in for the spinach is the food about to spoil
    assert hurried.reason == "Las acelgas aguantan hasta mañana. Con 1 cambio"


def test_a_main_ingredient_gives_way_only_where_the_recipe_accepts_it(
    foods: Catalogue, library: Library, stand_ins: StandIns
) -> None:
    stock = {"round-rice": 1000, "egg": 12, "fried-tomato": 400, "cooked-lentils": 400, "onion": 6}
    menu = carta(foods, library, stand_ins, stock)
    cuban = dish(menu, "cuban-style-rice-with-egg")  # any white rice does for it, and the recipe says so
    assert (cuban.have, cuban.reason) == (1, "Con arroz redondo en lugar de arroz basmati")
    assert "rice-with-lentils-and-onion" not in [one.id for one in menu.dishes]  # its rice is the dish


def test_one_pasta_shape_for_another_is_not_worth_a_word(
    foods: Catalogue, library: Library, stand_ins: StandIns
) -> None:
    stock = {"fusilli": 500, "canned-tuna": 3, "fried-tomato": 400, "onion": 6}
    pasta = dish(carta(foods, library, stand_ins, stock), "macaroni-with-tuna-and-tomato")
    assert (pasta.have, pasta.reason) == (1, "Nueva para ti")


def test_the_days_the_home_holds_count_a_stand_in_once(foods: Catalogue, library: Library, stand_ins: StandIns) -> None:
    dishes = [library["chickpeas-with-spinach"]]
    one_portion = at_home(foods, {"chickpeas": 400, "spinach": 300, "fried-tomato": 50})
    assert autonomy(dishes, foods, one_portion)[0] == 0  # as written, there is no crushed tomato for it
    assert autonomy(dishes, foods, one_portion, stand_ins)[0] == 0  # one meal with the fried tomato, not a day
    two_portions = at_home(foods, {"chickpeas": 400, "spinach": 300, "fried-tomato": 100})
    assert autonomy(dishes, foods, two_portions, stand_ins)[0] == 1  # two meals: one day of carta


# On the dish's page, at the hob and on the shopping list.


@pytest.fixture
def kitchen(make_client: MakeClient) -> TestClient:
    return make_client(clock=lambda: datetime(2026, 12, 1, 12, tzinfo=MADRID), timezone="Europe/Madrid")


def see(kitchen: TestClient, *some: str, **levels: str) -> None:
    seen = [{"food_id": food, "level": "some"} for food in some]
    seen += [{"food_id": food.replace("_", "-"), "level": level} for food, level in levels.items()]
    assert kitchen.post("/api/v1/pantry/review", json={"seen": seen}).status_code == 200


def page(kitchen: TestClient, dish_id: str, **params: Any) -> dict[str, dict[str, Any]]:
    answer = kitchen.get(f"/api/v1/dishes/{dish_id}", params=params)
    assert answer.status_code == 200, answer.text
    return {line["food_id"]: line for line in answer.json()["ingredients"]}


def test_a_missing_ingredient_says_what_to_use_in_its_place_and_how(kitchen: TestClient) -> None:
    see(kitchen, "chickpeas", "spinach", "fried-tomato", "garlic-powder")
    lines = page(kitchen, "chickpeas-with-spinach")  # one portion: 50 g of crushed tomato, a clove and a half

    assert lines["crushed-tomato"]["have"] == "instead"
    assert lines["crushed-tomato"]["instead"] == (
        "Usa 50 g de tomate frito. "
        "Ya lleva aceite, sal y algo de azúcar: sala menos y termina con un chorrito de vinagre."
    )
    # too little garlic powder to weigh: the advice gives it in spoonfuls
    assert lines["garlic"]["instead"].startswith("Usa ajo en polvo. Un cuarto de cucharadita rasa por diente.")
    assert (lines["spinach"]["have"], lines["spinach"]["instead"]) == ("all", None)
    assert (lines["cumin"]["have"], lines["cumin"]["instead"]) == ("none", None)  # nothing stands in for it


def test_what_is_there_is_topped_up_and_a_dish_can_have_its_own_advice(kitchen: TestClient) -> None:
    see(kitchen, "chickpeas", "spinach", "fried-tomato", "crushed-tomato", "cooked-lentils", "onion")
    kitchen.post("/api/v1/pantry/crushed-tomato/seen", json={"amount": 60})
    topped_up = page(kitchen, "chickpeas-with-spinach", portions=2)["crushed-tomato"]  # 60 g of the 100 it takes
    assert topped_up["instead"].startswith("Completa con 40 g de tomate frito.")

    kitchen.post("/api/v1/pantry/fried-tomato/seen", json={"level": "none"})
    kitchen.post("/api/v1/pantry/crushed-tomato/seen", json={"level": "some"})
    stew = page(kitchen, "quick-stewed-lentils")["fried-tomato"]  # the lentils say how they take crushed tomato
    assert (
        stew["instead"]
        == "Usa 50 g de tomate triturado. Échalo tal cual: en un guiso se cocina solo. Prueba de sal al final."
    )


def test_an_exact_ingredient_takes_nothing_in_its_place(kitchen: TestClient) -> None:
    see(kitchen, "hake", "garlic-powder", "dried-parsley")
    lines = page(kitchen, "hake-in-green-sauce")  # garlic and parsley are the green sauce
    assert (lines["garlic"]["have"], lines["garlic"]["instead"]) == ("none", None)
    assert (lines["parsley"]["have"], lines["parsley"]["instead"]) == ("none", None)


def test_cooking_takes_what_stood_in_from_the_pantry(kitchen: TestClient) -> None:
    def pantry() -> dict[str, float]:
        return {item["food"]["id"]: item["belief"]["amount"] for item in kitchen.get("/api/v1/pantry").json()}

    see(kitchen, "chickpeas", "chard", "fried-tomato")
    made = kitchen.post("/api/v1/dishes/chickpeas-with-spinach/cooked", json={"portions": 2})
    assert made.status_code == 200
    after = pantry()
    assert (after["chard"], after["fried-tomato"]) == (200, 300)  # 300 g of chard for the spinach, 100 g of tomato
    assert "spinach" not in after and "crushed-tomato" not in after  # nothing is taken of what was never there

    assert kitchen.post(f"/api/v1/events/{made.json()['group_id']}/undo").status_code == 204
    assert (pantry()["chard"], pantry()["fried-tomato"]) == (500, 400)


def test_the_list_does_not_send_for_what_something_at_home_stands_in_for(kitchen: TestClient) -> None:
    see(kitchen, "chickpeas", "fried-tomato", "paprika", "cumin", "garlic-powder", "onion", "macaroni")
    listed = kitchen.get("/api/v1/shopping").json()
    planned = {dish["id"]: dish for dish in listed["dishes"]}
    lines = {line["key"]: line for line in listed["lines"]}

    assert "chickpeas-with-spinach" in planned
    assert planned["chickpeas-with-spinach"]["says"] == "Faltan espinacas"  # not the tomato: fried tomato does
    assert "crushed-tomato" not in lines and "garlic" not in lines
    assert "Garbanzos con espinacas" in lines["spinach"]["dishes"]
