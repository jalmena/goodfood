from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from conftest import MakeClient
from goodfood import words

MADRID = ZoneInfo("Europe/Madrid")


@pytest.fixture
def kitchen(make_client: MakeClient) -> TestClient:
    return make_client(clock=lambda: datetime(2026, 12, 1, 12, tzinfo=MADRID), timezone="Europe/Madrid")


def dish(kitchen: TestClient, dish_id: str, **params: Any) -> dict[str, Any]:
    answer = kitchen.get(f"/api/v1/dishes/{dish_id}", params=params)
    assert answer.status_code == 200, answer.text
    page: dict[str, Any] = answer.json()
    return page


def lines(page: dict[str, Any]) -> list[str]:
    return [line["text"] for line in page["ingredients"]]


def pantry(kitchen: TestClient) -> dict[str, float]:
    return {item["food"]["id"]: item["belief"]["amount"] for item in kitchen.get("/api/v1/pantry").json()}


def test_a_dish_reads_as_a_cook_would_write_it(kitchen: TestClient) -> None:
    hake = dish(kitchen, "hake-in-green-sauce", portions=2)  # the two portions it is written for
    assert (hake["name"], hake["portions"], hake["hands_on_min"], hake["total_min"]) == (
        "Merluza en salsa verde",
        2,
        15,
        25,
    )
    assert lines(hake) == [
        "400 g de merluza, en lomos, con su piel",
        "3 dientes de ajo, en láminas",
        "1 manojo pequeño de perejil, picado",
        "1 cucharada rasa de harina",
        "200 ml de caldo de verduras",
        "100 g de guisantes congelados",
        "3 cucharadas de aceite de oliva",
        "sal",
    ]
    assert (hake["vegetarian"], hake["other"], hake["needs"]) == (False, "Alubias blancas en salsa verde", ["fuego"])
    assert len(hake["steps"]) == 5 and hake["technique"].startswith("Ligar una salsa")
    assert hake["cooked_here"] is False


def test_a_dish_opens_at_what_the_household_cooks_at_a_time(kitchen: TestClient) -> None:
    alone = dish(kitchen, "hake-in-green-sauce")  # one portion, until the household says otherwise
    assert alone["portions"] == 1 and lines(alone)[0] == "200 g de merluza, en lomos, con su piel"

    assert kitchen.get("/api/v1/kitchen").json() == {"portions": 1}
    assert kitchen.put("/api/v1/kitchen", json={"portions": 2}).json() == {"portions": 2}
    both = dish(kitchen, "hake-in-green-sauce")
    assert both["portions"] == 2 and lines(both)[0] == "400 g de merluza, en lomos, con su piel"
    assert dish(kitchen, "hake-in-green-sauce", portions=1)["portions"] == 1  # asking still has the last word

    assert kitchen.put("/api/v1/kitchen", json={"portions": 0}).status_code == 422
    assert kitchen.put("/api/v1/kitchen", json={"portions": 9}).status_code == 422


def test_a_dish_is_scaled_to_the_portions_asked_for(kitchen: TestClient) -> None:
    assert lines(dish(kitchen, "hake-in-green-sauce", portions=1))[:4] == [
        "200 g de merluza, en lomos, con su piel",
        "1½ dientes de ajo, en láminas",
        "½ manojo pequeño de perejil, picado",
        "½ cucharada rasa de harina",
    ]
    artichokes = lines(dish(kitchen, "artichokes-with-egg", portions=1))
    assert artichokes[:3] == ["3 alcachofas", "2 huevos", "¼ limón"]
    assert lines(dish(kitchen, "artichokes-with-egg", portions=4))[:3] == ["12 alcachofas", "8 huevos", "1 limón"]


def test_the_vegetarian_version_is_its_own_dish(kitchen: TestClient) -> None:
    beans = dish(kitchen, "hake-in-green-sauce", vegetarian="true", portions=2)
    assert (beans["name"], beans["vegetarian"], beans["other"]) == (
        "Alubias blancas en salsa verde",
        True,
        "Merluza en salsa verde",
    )
    assert lines(beans)[0] == "400 g de alubias blancas cocidas, escurridas y enjuagadas"
    assert (beans["hands_on_min"], beans["total_min"], len(beans["steps"])) == (10, 15, 4)

    dal = dish(kitchen, "red-lentil-dal", vegetarian="true")
    assert (dal["name"], dal["other"]) == ("Dal de lentejas rojas con espinacas", None)  # it has only one version


def test_a_step_says_how_to_set_the_oven(kitchen: TestClient) -> None:
    roast = dish(kitchen, "roast-chicken-with-potatoes")
    assert roast["needs"] == ["aire forzado"]
    assert [step["oven"] for step in roast["steps"]] == [
        None,
        "Aire forzado a 200 °C, 15 min, con el horno ya caliente",
        None,
        "Aire forzado a 200 °C, 25 min, con el horno ya caliente",
        None,
    ]
    assert dish(kitchen, "crisp-cauliflower-with-tahini")["steps"][1]["oven"] == "Crisp, 3 min"


def test_a_dish_marks_what_is_at_home_and_what_the_label_must_settle(kitchen: TestClient) -> None:
    def have(page: dict[str, Any]) -> dict[str, str]:
        return {line["food_id"]: line["have"] for line in page["ingredients"]}

    nothing = have(dish(kitchen, "green-curry-with-broccoli", portions=2))
    assert (nothing["chicken-breast"], nothing["olive-oil"], nothing["salt"]) == ("none", "uncounted", "uncounted")

    kitchen.post("/api/v1/pantry/chicken-breast/bought", json={"amount": 200})
    kitchen.post("/api/v1/pantry/broccoli/bought", json={})
    some = have(dish(kitchen, "green-curry-with-broccoli", portions=2))
    assert (some["chicken-breast"], some["broccoli"]) == ("some", "all")  # 200 g of the 300 it asks for, for two
    assert have(dish(kitchen, "green-curry-with-broccoli"))["chicken-breast"] == "all"  # and enough for one

    curry = dish(kitchen, "green-curry-with-broccoli", portions=2)
    paste = next(line for line in curry["ingredients"] if line["food_id"] == "green-curry-paste")
    assert paste["check_label"] is True and paste["text"] == "2 cucharadas de pasta de curri verde"


def test_cooking_a_dish_takes_its_food_from_the_pantry_and_can_be_taken_back(kitchen: TestClient) -> None:
    kitchen.post("/api/v1/pantry/egg/bought", json={"amount": 12})
    kitchen.post("/api/v1/pantry/artichoke/bought", json={"amount": 6})
    kitchen.post("/api/v1/pantry/lemon/bought", json={"amount": 2})

    made = kitchen.post("/api/v1/dishes/artichokes-with-egg/cooked", json={"portions": 2})
    assert made.status_code == 200
    after = pantry(kitchen)
    assert (after["egg"], after["lemon"]) == (8, 1.5) and "artichoke" not in after
    assert dish(kitchen, "artichokes-with-egg")["cooked_here"] is True

    assert kitchen.post(f"/api/v1/events/{made.json()['group_id']}/undo").status_code == 204
    restored = pantry(kitchen)
    assert (restored["egg"], restored["artichoke"], restored["lemon"]) == (12, 6, 2)
    assert dish(kitchen, "artichokes-with-egg")["cooked_here"] is False


def test_cooking_for_one_takes_half_and_an_optional_ingredient_counts_only_if_it_was_there(kitchen: TestClient) -> None:
    for food, amount in {"chicken-breast": 300, "broccoli": 1, "coconut-milk": 400, "lime": 2}.items():
        kitchen.post(f"/api/v1/pantry/{food}/bought", json={"amount": amount})
    kitchen.post("/api/v1/dishes/green-curry-with-broccoli/cooked", json={})  # one portion is what this home cooks
    after = pantry(kitchen)
    assert (after["chicken-breast"], after["broccoli"], after["coconut-milk"]) == (150, 0.5, 200)
    assert after["lime"] == 1.75  # the lime is optional and was at home, so goodfood takes it as used
    assert "basmati-rice" not in after  # it was never there: using it leaves nothing to show


def test_cooking_one_portion_leaves_the_rest_of_the_packs_and_the_dish_stays_on_the_carta(kitchen: TestClient) -> None:
    for food in ("red-lentils", "crushed-tomato", "basmati-rice", "onion"):
        kitchen.post(f"/api/v1/pantry/{food}/bought", json={})

    def on_the_carta() -> float:
        dishes = kitchen.get("/api/v1/carta").json()["dishes"]
        have: float = next(found["have"] for found in dishes if found["id"] == "red-lentil-dal")
        return have

    assert on_the_carta() == 0.75  # everything but the spinach and the lemon
    kitchen.post("/api/v1/dishes/red-lentil-dal/cooked", json={"portions": 1})
    assert pantry(kitchen)["red-lentils"] == 420
    assert on_the_carta() == 0.75


@pytest.mark.parametrize(
    ("method", "path", "body", "status"),
    [
        ("get", "/api/v1/dishes/paella", None, 404),
        ("post", "/api/v1/dishes/paella/cooked", {}, 404),
        ("get", "/api/v1/dishes/red-lentil-dal?portions=0", None, 422),
        ("post", "/api/v1/dishes/red-lentil-dal/cooked", {"portions": 40}, 422),
    ],
)
def test_what_makes_no_sense_about_a_dish_is_refused(
    kitchen: TestClient, method: str, path: str, body: dict[str, Any] | None, status: int
) -> None:
    answer = kitchen.get(path) if method == "get" else kitchen.post(path, json=body)
    assert answer.status_code == status


def test_a_walk_through_the_kitchen_is_told_in_one_go_and_taken_back_in_one(kitchen: TestClient) -> None:
    seen = [
        {"food_id": "egg", "level": "plenty"},
        {"food_id": "spinach", "level": "low"},
        {"food_id": "round-rice", "level": "some"},
    ]
    told = kitchen.post("/api/v1/pantry/review", json={"seen": seen})
    assert told.status_code == 200 and told.json()["count"] == 3
    assert {food: pantry(kitchen)[food] for food in ("egg", "spinach", "round-rice")} == {
        "egg": 24,
        "spinach": 75,
        "round-rice": 1000,
    }
    assert kitchen.get("/api/v1/carta").json()["pantry_known"] is True

    assert kitchen.post(f"/api/v1/events/{told.json()['group_id']}/undo").status_code == 204
    assert not {"egg", "spinach", "round-rice"} & set(pantry(kitchen))


@pytest.mark.parametrize(
    ("seen", "status"),
    [
        ([], 422),
        ([{"food_id": "egg", "level": "some"}, {"food_id": "egg", "level": "low"}], 422),  # a food named twice
        ([{"food_id": "egg", "level": "heaps"}], 422),
        ([{"food_id": "egg", "level": "some"}, {"food_id": "unicorn", "level": "some"}], 404),
    ],
)
def test_a_review_with_a_mistake_records_nothing(kitchen: TestClient, seen: list[dict[str, str]], status: int) -> None:
    assert kitchen.post("/api/v1/pantry/review", json={"seen": seen}).status_code == status
    assert "egg" not in pantry(kitchen)


@pytest.mark.parametrize(
    ("number", "pieces", "grams"),
    [
        (0.1, "¼", "1"),
        (0.5, "½", "1"),
        (1, "1", "1"),
        (1.5, "1½", "2"),
        (2.75, "2¾", "3"),
        (12, "12", "12"),
        (148, "148", "150"),
    ],
)
def test_numbers_read_as_a_cook_says_them(number: float, pieces: str, grams: str) -> None:
    assert words.count(number) == pieces
    assert words.measure(number) == grams
