from datetime import datetime
from typing import Any, get_args
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from conftest import MakeClient
from goodfood.config import EQUIPMENT
from goodfood.recipes import Equipment

MADRID = ZoneInfo("Europe/Madrid")


@pytest.fixture
def kitchen(make_client: MakeClient) -> TestClient:
    return make_client(clock=lambda: datetime(2026, 12, 1, 12, tzinfo=MADRID), timezone="Europe/Madrid")


def offered(kitchen: TestClient) -> dict[str, dict[str, Any]]:
    return {food["id"]: food for food in kitchen.get("/api/v1/foods").json()}


def in_the_pantry(kitchen: TestClient, food_id: str) -> dict[str, Any]:
    belief: dict[str, Any] = next(
        item["belief"] for item in kitchen.get("/api/v1/pantry").json() if item["food"]["id"] == food_id
    )
    return belief


def test_a_household_says_where_it_keeps_a_food_and_goodfood_asks_about_it_there(kitchen: TestClient) -> None:
    onion = offered(kitchen)["onion"]
    assert (onion["place"], onion["keeps"], onion["usual"]) == ("pantry", 30, None)

    moved = kitchen.put("/api/v1/foods/onion/place", json={"place": "fridge"})
    assert moved.status_code == 200
    assert (moved.json()["place"], moved.json()["keeps"], moved.json()["usual"]) == ("fridge", 60, "pantry")
    assert offered(kitchen)["onion"]["place"] == "fridge"  # the walk through the kitchen now has it in the fridge
    assert offered(kitchen)["garlic"]["place"] == "pantry"  # and nothing else moved


def test_what_is_already_at_home_follows_the_food_to_its_place(kitchen: TestClient) -> None:
    kitchen.post("/api/v1/pantry/onion/bought", json={})
    before = in_the_pantry(kitchen, "onion")
    assert (before["place"], before["days_left"]) == ("pantry", 30)

    kitchen.put("/api/v1/foods/onion/place", json={"place": "fridge"})
    after = in_the_pantry(kitchen, "onion")
    assert (after["place"], after["days_left"]) == ("fridge", 60)  # two months in the fridge, says the source


def test_saying_the_usual_place_again_takes_the_note_away(kitchen: TestClient) -> None:
    kitchen.put("/api/v1/foods/onion/place", json={"place": "fridge"})
    back = kitchen.put("/api/v1/foods/onion/place", json={"place": "pantry"}).json()
    assert (back["place"], back["keeps"], back["usual"]) == ("pantry", 30, None)


def test_a_food_the_source_says_nothing_about_elsewhere_keeps_its_usual_shelf_life(kitchen: TestClient) -> None:
    eggs = kitchen.put("/api/v1/foods/egg/place", json={"place": "pantry"}).json()
    assert (eggs["place"], eggs["keeps"], eggs["usual"]) == ("pantry", 35, "fridge")


def test_a_food_nobody_gave_a_freezing_time_for_can_still_be_kept_in_the_freezer(kitchen: TestClient) -> None:
    answer = kitchen.put("/api/v1/foods/spinach/place", json={"place": "freezer"})
    assert answer.status_code == 200, answer.text
    spinach = answer.json()
    # Nobody checked how long it freezes for, so it is counted on without a last day. What the source says of
    # it is still said, for the fridge it is usually kept in.
    assert (spinach["place"], spinach["keeps"], spinach["usual"]) == ("freezer", None, "fridge")
    assert (spinach["elsewhere"], spinach["source"]) == ({"fridge": 5}, "foodkeeper")
    assert offered(kitchen)["spinach"]["place"] == "freezer"


def test_bread_kept_in_the_freezer_is_counted_on_for_as_long_as_it_freezes(kitchen: TestClient) -> None:
    bread = kitchen.put("/api/v1/foods/bread/place", json={"place": "freezer"}).json()
    assert (bread["place"], bread["keeps"], bread["usual"]) == ("freezer", 90, "pantry")
    kitchen.post("/api/v1/pantry/bread/bought", json={})
    assert in_the_pantry(kitchen, "bread")["place"] == "freezer"


@pytest.mark.parametrize(
    ("food", "body", "status"),
    [("unicorn", {"place": "fridge"}, 404), ("onion", {"place": "cellar"}, 422), ("onion", {}, 422)],
)
def test_a_move_that_makes_no_sense_is_refused(
    kitchen: TestClient, food: str, body: dict[str, str], status: int
) -> None:
    assert kitchen.put(f"/api/v1/foods/{food}/place", json=body).status_code == status
    assert offered(kitchen)["onion"]["place"] == "pantry"


def test_moving_a_food_needs_the_account(make_client: MakeClient) -> None:
    stranger = make_client(signed_in=False)
    assert stranger.put("/api/v1/foods/onion/place", json={"place": "fridge"}).status_code == 401


def test_generic_pasta_is_no_longer_offered_and_what_a_kitchen_holds_of_it_stays(kitchen: TestClient) -> None:
    assert "pasta" not in offered(kitchen)
    assert {"macaroni", "fusilli", "spaghetti", "soup-noodles", "ravioli", "tortellini"} <= set(offered(kitchen))
    found = [food["id"] for food in kitchen.get("/api/v1/foods", params={"q": "pasta"}).json()]
    assert "pasta" not in found and "green-curry-paste" in found  # "pasta de curri verde" is another thing

    kitchen.post("/api/v1/pantry/pasta/seen", json={"level": "some"})  # told before the catalogue split it
    assert in_the_pantry(kitchen, "pasta")["level"] == "some"


EVERYTHING = ["hob", "blender", "microwave", "forced-air", "crisp", "grill", "steamer"]
#: The one dish that asks for forced air and for nothing else.
ROAST = "roast-chicken-with-potatoes"


def on_the_menu(kitchen: TestClient) -> set[str]:
    return {dish["id"] for dish in kitchen.get("/api/v1/menu").json()["dishes"]}


def with_a_chicken_to_roast(kitchen: TestClient) -> None:
    seen = [{"food_id": food, "level": "plenty"} for food in ("chicken-thigh", "potato", "lemon")]
    assert kitchen.post("/api/v1/pantry/review", json={"seen": seen}).status_code == 200


def test_a_kitchen_may_have_exactly_what_a_recipe_may_ask_for() -> None:
    assert get_args(Equipment) == EQUIPMENT == tuple(EVERYTHING)


def test_a_kitchen_nobody_described_is_taken_to_have_everything(kitchen: TestClient) -> None:
    assert kitchen.get("/api/v1/kitchen").json()["equipment"] == EVERYTHING


def test_the_household_says_what_its_kitchen_has_and_a_dish_that_asks_for_more_leaves_the_menu(
    kitchen: TestClient,
) -> None:
    with_a_chicken_to_roast(kitchen)
    assert ROAST in on_the_menu(kitchen)

    said = kitchen.put("/api/v1/kitchen", json={"equipment": ["microwave", "hob"]})
    assert said.status_code == 200
    assert said.json()["equipment"] == ["hob", "microwave"]  # listed as a kitchen is always listed
    assert ROAST not in on_the_menu(kitchen)
    assert said.json()["portions"] == 1  # what was not mentioned stays as it was

    back = kitchen.put("/api/v1/kitchen", json={"equipment": ["hob", "microwave", "forced-air"]})
    assert back.status_code == 200 and ROAST in on_the_menu(kitchen)


def test_the_menu_says_how_many_dishes_the_kitchen_leaves_out(kitchen: TestClient) -> None:
    with_a_chicken_to_roast(kitchen)
    assert kitchen.get("/api/v1/menu").json()["left_out"] == 0

    assert kitchen.put("/api/v1/kitchen", json={"equipment": ["forced-air"]}).status_code == 200
    short = kitchen.get("/api/v1/menu").json()
    # Nearly every dish wants the hob. A menu this short is the kitchen's doing, not the pantry's, and says so.
    assert short["left_out"] >= 18 and [dish["id"] for dish in short["dishes"]] == [ROAST]


def test_the_shopping_list_plans_no_dish_this_kitchen_cannot_cook(kitchen: TestClient) -> None:
    with_a_chicken_to_roast(kitchen)
    assert kitchen.get("/api/v1/shopping").json()["dishes"]

    assert kitchen.put("/api/v1/kitchen", json={"equipment": []}).status_code == 200
    assert kitchen.get("/api/v1/shopping").json()["dishes"] == []


def test_what_the_operator_declared_stands_until_the_household_says_otherwise(make_client: MakeClient) -> None:
    kitchen = make_client(kitchen="blender, hob")
    assert kitchen.get("/api/v1/kitchen").json()["equipment"] == ["hob", "blender"]

    said = kitchen.put("/api/v1/kitchen", json={"equipment": ["hob", "blender", "grill"]})
    assert said.json()["equipment"] == ["hob", "blender", "grill"]
    assert kitchen.get("/api/v1/kitchen").json()["equipment"] == ["hob", "blender", "grill"]


def test_equipment_no_recipe_knows_of_is_refused(kitchen: TestClient) -> None:
    assert kitchen.put("/api/v1/kitchen", json={"equipment": ["hob", "wok"]}).status_code == 422
    assert kitchen.get("/api/v1/kitchen").json()["equipment"] == EVERYTHING
