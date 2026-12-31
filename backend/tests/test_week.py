from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from conftest import MakeClient
from goodfood.catalogue import Catalogue, load_catalogue
from goodfood.plates import Plates, load_plates
from goodfood.recipes import Library, load_library
from goodfood.week import Facts, Leaning, facts_of, find, lean, of_dish, of_plate

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime(2026, 12, 1, 12, tzinfo=MADRID)


@pytest.fixture(scope="module")
def foods() -> Catalogue:
    return load_catalogue()


@pytest.fixture(scope="module")
def library(foods: Catalogue) -> Library:
    return load_library(foods)


@pytest.fixture(scope="module")
def plates(foods: Catalogue) -> Plates:
    return load_plates(foods)


# What a meal holds.


def test_the_protein_of_a_meal_is_that_of_what_is_eaten_of_its_foods(foods: Catalogue) -> None:
    def protein(**parts: float) -> float | None:
        return facts_of([(foods[food.replace("_", "-")], amount) for food, amount in parts.items()]).protein

    assert protein(chicken_breast=150) == 35.1  # 23.4 g in 100 g
    assert protein(egg=2) == 13.4  # two eggs of 60 g, less their shells
    assert protein(chickpeas=200, spinach=150) == 17.4
    assert protein(paprika=5) is None  # nobody looked its protein up: it is not known, which is not zero
    assert protein(paprika=5, egg=1) == 6.7


def test_a_meal_counts_as_what_it_holds_enough_of(foods: Catalogue) -> None:
    def has(**parts: float) -> set[str]:
        return set(facts_of([(foods[food.replace("_", "-")], amount) for food, amount in parts.items()]).has)

    assert has(chickpeas=200) == {"legumes"}
    assert has(dried_lentils=30) == {"legumes"}  # thirty grams dry are seventy-five on the plate
    assert has(chickpeas=40) == set()  # a spoonful in a salad is not a serving of legumes
    assert has(hake=180) == {"fish"} and has(salmon=150) == {"fish", "oily-fish"}
    assert has(chicken_thigh=150, serrano_ham=20) == {"poultry", "processed-meat"}
    assert has(minced_beef=150, potato=200) == {"red-meat"}  # a potato is not the vegetables the guidelines mean
    assert has(spinach=100, lemon=1, apple=1) == {"vegetables", "fruit"}  # nor is a squeeze of lemon fruit


def test_the_same_plant_in_another_shape_is_one_plant(foods: Catalogue) -> None:
    parts = [
        (foods[food], amount)
        for food, amount in {"macaroni": 100, "bread": 60, "tomato": 1, "crushed-tomato": 100}.items()
    ]
    assert facts_of(parts).plants == {"wheat", "tomato"}
    assert facts_of([(foods["paprika"], 5), (foods["olive-oil"], 20)]).plants == set()  # spices and oil are not counted


def test_an_everyday_plate_is_read_from_the_table_or_made_of_foods(foods: Catalogue, plates: Plates) -> None:
    paella = of_plate(plates["paella"], foods)
    assert (paella.protein, set(paella.has), set(paella.plants)) == (
        27.5,
        {"fish", "poultry"},
        {"rice", "green-beans", "tomato"},
    )
    assert of_plate(plates["paella"], foods, servings=2).protein == 55.0

    lentils = of_plate(plates["lentils-with-chorizo"], foods)
    assert lentils.protein == pytest.approx(22.7, abs=0.2)  # 80 g of dry lentils carry most of it
    # The chorizo is said, since no food stands for it. The carrot and the onion make half a serving of vegetables.
    assert set(lentils.has) == {"legumes", "processed-meat", "vegetables"}
    assert "cooked-lentils" in lentils.plants and "carrot" in lentils.plants


def test_a_dish_of_goodfood_s_own_is_counted_for_the_portions_eaten(foods: Catalogue, library: Library) -> None:
    hake = library["hake-in-green-sauce"]
    one = of_dish(hake.version(), 1, hake.serves, foods)
    more = of_dish(hake.version(), 1.5, hake.serves, foods)
    assert one.protein == pytest.approx(39.3, abs=0.5) and more.protein == pytest.approx(59.0, abs=0.7)
    assert set(one.has) == {"fish"}


def test_the_plates_that_ship_are_right(foods: Catalogue, plates: Plates) -> None:
    assert len(plates) >= 40
    for plate in plates:
        facts = of_plate(plate, foods)
        assert facts.protein is not None and 0 < facts.protein < 90, plate.id
    assert [plate.name for plate in plates.search("lentejas")] == ["Lentejas con chorizo"]
    assert plates.search("yaya")[0].id == "lentils-with-chorizo"  # found by another of its names
    assert [plate.id for plate in plates.search("boca")][:2] == ["tuna-sandwich", "ham-sandwich"]
    assert plates.search("") == [] and plates.search("zzz") == []


def test_what_can_be_written_down_is_found_by_name(plates: Plates, library: Library) -> None:
    found = [(one.kind, one.name) for one in find("lentejas", plates, library)]
    assert found[0] == ("plate", "Lentejas con chorizo")
    assert ("dish", "Lentejas estofadas rápidas") in found and ("dish", "Dal de lentejas rojas con espinacas") in found


@pytest.mark.parametrize(
    ("written", "why"),
    [
        ('name = "x"', "one of the two"),
        ('name = "x"\nmade_of = { egg = 1 }\ngrams = 100', "one of the two"),
        ('name = "x"\nmade_of = { unicorn = 1 }', "'unicorn' is not in the catalogue"),
        ('name = "x"\nmade_of = { egg = 0 }', "positive amount"),
        ('name = "x"\ngrams = 100\nciqual = 1\nprotein_g = 5\nhas = ["cheese"]', "has"),
    ],
)
def test_a_plate_with_a_mistake_is_refused(foods: Catalogue, tmp_path: Any, written: str, why: str) -> None:
    path = tmp_path / "plates.toml"
    path.write_text(f"[x]\n{written}\n", encoding="utf-8")
    with pytest.raises(ValueError, match=why):
        load_plates(foods, path)


# What the week asks of the next dishes.


def meal(*has: str, protein: float | None = 10.0) -> Facts:
    return Facts(protein=protein, has=frozenset(has), plants=frozenset())


def test_a_week_says_what_it_is_short_of_only_once_it_has_seen_a_few_meals() -> None:
    plain = meal("vegetables")
    assert lean([plain, plain], "health") == Leaning(each="vegetables")  # two meals tell nothing
    three = lean([plain] * 3, "health")
    assert (dict(three.short), three.enough_meat) == ({"legumes": 0, "fish": 0}, False)


def test_a_weekly_yardstick_is_read_at_the_pace_of_the_meals_seen() -> None:
    pulses, other = meal("legumes"), meal()
    # Seven dinners written down, two of them pulses: on their way to four in a week of fourteen meals.
    assert "legumes" not in lean([pulses] * 2 + [other] * 5, "health").short
    assert lean([pulses] + [other] * 6, "health").short["legumes"] == 1
    # Every meal of the week written down: three servings are short of the four, and four are not.
    assert lean([pulses] * 3 + [other] * 11, "health").short["legumes"] == 3
    assert "legumes" not in lean([pulses] * 4 + [other] * 10, "health").short
    assert "fish" not in lean([meal("fish")] + [other] * 3, "health").short  # one in four is on its way to three


def test_the_week_has_had_its_meat_at_what_the_guidelines_stop_at() -> None:
    meat = [meal("poultry"), meal("red-meat"), meal("processed-meat")]
    assert lean(meat, "health").enough_meat is True
    assert lean([*meat[:2], meal()], "health").enough_meat is False


def test_the_goal_says_what_every_meal_is_asked_for() -> None:
    assert (lean([], "health").each, lean([], "maintain").each) == ("vegetables", "vegetables")
    assert (lean([], "lose").each, lean([], "gain").each) == ("protein", "protein")


def test_a_meal_is_worth_more_for_what_the_week_asks_and_less_for_what_it_has_had() -> None:
    asks = Leaning(short={"legumes": 0, "fish": 1}, enough_meat=True, each="protein")
    assert asks.brings(meal("legumes", "vegetables")) == ["legumes"]
    assert asks.pull(meal("legumes", protein=12)) == 0.5
    assert asks.pull(meal("legumes", "fish", protein=25)) == 1.5  # both of what is short, and protein enough
    assert asks.pull(meal("poultry", protein=30)) == -0.5  # protein enough, and one more serving of meat
    assert asks.pull(meal("vegetables", protein=None)) == 0
    assert Leaning(each="vegetables").pull(meal("vegetables")) == 0.5
    assert Leaning().pull(meal("legumes", "poultry", protein=40)) == 0  # a week that asks for nothing


# The week.


class Clock:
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
def home(make_client: MakeClient, clock: Clock) -> TestClient:
    return make_client(clock=clock, timezone="Europe/Madrid", sample_guest="Luz")


def the_week(home: TestClient) -> dict[str, Any]:
    answer = home.get("/api/v1/week")
    assert answer.status_code == 200, answer.text
    week: dict[str, Any] = answer.json()
    return week


def gauges(home: TestClient) -> dict[str, dict[str, Any]]:
    return {gauge["key"]: gauge for gauge in the_week(home)["gauges"]}


def ate(home: TestClient, **said: Any) -> str:
    answer = home.post("/api/v1/week/meals", json=said)
    assert answer.status_code == 200, answer.text
    meal: str = answer.json()["id"]
    return meal


def test_a_week_nobody_has_told_anything_about_says_so(home: TestClient) -> None:
    week = the_week(home)
    assert week["meals"] == [] and week["says"].startswith("Todavía no he visto qué comes.")
    assert (week["day"], week["since"], week["goal"]) == ("2026-12-01", "2026-11-25", "health")
    read = [(gauge["key"], gauge["count"], gauge["of"]) for gauge in week["gauges"]]
    assert read == [
        ("vegetables", 0, 0),
        ("protein", 0, 0),
        ("legumes", 0, 4),
        ("fish", 0, 3),
        ("meat", 0, 3),
        ("variety", 0, 30),
    ]
    assert {gauge["key"]: gauge["standing"] for gauge in week["gauges"]} == {
        "vegetables": "established",
        "protein": "estimated",
        "legumes": "established",
        "fish": "established",
        "meat": "established",
        "variety": "disputed",
    }


def test_the_goal_decides_what_the_week_looks_at_first(home: TestClient) -> None:
    owner = home.get("/api/v1/diners").json()[0]
    assert [gauge["key"] for gauge in the_week(home)["gauges"] if gauge["leads"]] == ["vegetables"]
    home.put(f"/api/v1/diners/{owner['id']}", json={"name": "Ana", "goal": "gain"})
    week = the_week(home)
    assert (week["goal"], week["gauges"][0]["key"], week["gauges"][0]["leads"]) == ("gain", "protein", True)


def test_a_dish_cooked_counts_for_what_the_owner_ate_of_it(home: TestClient) -> None:
    owner, guest = home.get("/api/v1/diners").json()
    home.post("/api/v1/dishes/chickpeas-with-spinach/cooked", json={})  # one meal, alone

    meal = the_week(home)["meals"][0]
    assert (meal["name"], meal["outside"], meal["known"], meal["protein"], meal["id"]) == (
        "Garbanzos con espinacas",
        False,
        True,
        18.4,
        None,
    )
    assert set(meal["has"]) == {"legumes", "vegetables"}
    assert meal["group_id"] is not None  # what to take back, should it not have been cooked after all
    protein = gauges(home)["protein"]
    assert (protein["count"], protein["of"], protein["says"], protein["marks"]) == (
        0,
        1,
        "La comida no llega a 20 g de proteína",
        [0.92],
    )

    # The same dish for two: the guest ate her share, and it is not the owner's protein.
    home.post("/api/v1/dishes/chickpeas-with-spinach/cooked", json={"guests": [guest["id"]]})
    assert [meal["protein"] for meal in the_week(home)["meals"]] == [18.4, 18.4]
    assert gauges(home)["protein"]["says"] == "Ninguna de las 2 comidas llega a 20 g de proteína"

    # Somebody who eats a portion and a half ate that much of it.
    home.put(f"/api/v1/diners/{owner['id']}", json={"name": "Ana", "appetite": 1.5})
    home.post("/api/v1/dishes/chickpeas-with-spinach/cooked", json={})
    assert sorted(meal["protein"] for meal in the_week(home)["meals"]) == [18.4, 18.4, 27.6]
    assert gauges(home)["protein"]["says"] == "1 de 3 comidas llega a 20 g de proteína"


def test_a_meal_eaten_out_counts_for_the_week_and_leaves_the_pantry_alone(home: TestClient, clock: Clock) -> None:
    pantry_before = home.get("/api/v1/pantry").json()
    paella = ate(home, plate="paella")
    ate(home, text="  cena   de empresa ")
    ate(home, dish="red-lentil-dal", days_ago=2)

    week = the_week(home)
    meals = {meal["name"]: meal for meal in week["meals"]}
    assert week["says"] == (
        "3 comidas en siete días, entre lo que has cocinado y lo que has apuntado. "
        "De una no sé qué llevaba, así que no cuenta."
    )
    assert week["owner_id"] == home.get("/api/v1/diners").json()[0]["id"]
    assert (meals["Paella"]["outside"], meals["Paella"]["protein"], meals["Paella"]["id"]) == (True, 27.5, paella)
    assert (meals["cena de empresa"]["protein"], meals["cena de empresa"]["has"]) == (None, [])
    assert (meals["cena de empresa"]["known"], meals["Paella"]["known"]) == (False, True)
    assert meals["Dal de lentejas rojas con espinacas"]["day"] == "2026-11-29"
    assert week["meals"][-1]["name"] == "Dal de lentejas rojas con espinacas"  # the newest first
    assert gauges(home)["protein"]["of"] == 2  # nothing is known of the dinner but its name: it is left out
    assert home.get("/api/v1/pantry").json() == pantry_before

    assert home.delete(f"/api/v1/week/meals/{paella}").status_code == 204
    assert "Paella" not in [meal["name"] for meal in the_week(home)["meals"]]
    assert home.delete(f"/api/v1/week/meals/{paella}").status_code == 204  # already gone

    clock.pass_days(6)
    assert [meal["name"] for meal in the_week(home)["meals"]] == ["cena de empresa"]  # the dal is eight days old


def test_the_week_reads_each_thing_against_its_yardstick(home: TestClient) -> None:
    for plate in ("grilled-salmon", "steak-and-chips", "ham-sandwich", "lentils-with-chorizo", "mixed-salad", "fruit"):
        ate(home, plate=plate)
    read = gauges(home)

    assert (read["fish"]["count"], read["fish"]["of"], read["fish"]["says"]) == (
        2,
        3,
        "2 raciones de pescado, 2 de azul",
    )
    assert read["fish"]["marks"] == [1.0, 1.0, 0.0]  # the salmon and the tuna of the salad; one short of the three
    assert (read["legumes"]["count"], read["legumes"]["says"]) == (1, "1 ración de legumbres")
    assert (read["meat"]["count"], read["meat"]["at_most"], read["meat"]["says"]) == (
        3,
        True,
        "3 raciones de carne, 3 de roja o procesada",
    )
    assert read["meat"]["marks"] == []  # a ceiling draws nothing: a row of marks would look like a thing reached
    ate(home, plate="roast-chicken")
    assert gauges(home)["meat"]["says"] == "4 raciones de carne, 3 de roja o procesada: más de las 3 que se aconsejan"
    assert gauges(home)["vegetables"]["says"] == "4 de 7 comidas llevan verdura y 1 lleva fruta"
    # The salmon's vegetables, the lentils' carrot and onion, the salad, and the half tomato in the sandwich.
    assert read["vegetables"]["says"] == "4 de 6 comidas llevan verdura y 1 lleva fruta"
    assert read["variety"]["count"] >= 10 and read["variety"]["says"].endswith("vegetales distintos")
    assert "AESAN, 2022" in read["meat"]["basis"] and "ISSN, 2017" in read["protein"]["basis"]


def test_a_dish_that_was_not_cooked_after_all_leaves_the_week_and_gives_the_pantry_its_food_back(
    home: TestClient,
) -> None:
    told = home.post("/api/v1/pantry/review", json={"seen": [{"food_id": "chickpeas", "level": "plenty"}]})
    assert told.status_code == 200, told.text
    before = home.get("/api/v1/pantry").json()
    home.post("/api/v1/dishes/chickpeas-with-spinach/cooked", json={})
    assert home.get("/api/v1/pantry").json() != before

    cooked = the_week(home)["meals"][0]
    assert home.post(f"/api/v1/events/{cooked['group_id']}/undo", json={}).status_code == 204
    assert the_week(home)["meals"] == [] and home.get("/api/v1/pantry").json() == before


def test_what_the_week_is_short_of_weighs_on_the_menu(home: TestClient) -> None:
    cupboard = ("chickpeas", "basmati-rice", "onion", "fried-tomato", "cooking-cream", "macaroni", "canned-tuna", "egg")
    for food in cupboard:
        home.post(f"/api/v1/pantry/{food}/bought", json={})

    def menu() -> list[dict[str, Any]]:
        dishes: list[dict[str, Any]] = home.get("/api/v1/menu").json()["dishes"]
        return dishes

    ate(home, plate="spanish-omelette")
    ate(home, plate="steak-and-chips")
    assert not any(dish["reason"].startswith("Esta semana") for dish in menu())  # two meals tell nothing yet

    ate(home, plate="pizza")  # three meals, and neither pulses nor fish in any of them
    said = {dish["id"]: (dish["reason"], dish["reason_kind"]) for dish in menu() if dish["reason"].startswith("Esta")}
    assert said == {
        "chickpea-curry-with-rice": ("Esta semana no he visto legumbres", "good"),
        "macaroni-with-tuna-and-tomato": ("Esta semana no he visto pescado", "good"),
    }
    assert menu()[0]["id"] == "chickpea-curry-with-rice"  # pulses, and the vegetables the owner's goal asks for
    assert [dish["have"] == 1 for dish in menu()] == sorted((dish["have"] == 1 for dish in menu()), reverse=True)


def test_what_can_be_eaten_is_found_over_the_api(home: TestClient) -> None:
    found = home.get("/api/v1/week/plates", params={"q": "tortilla"}).json()
    assert {"kind": "plate", "id": "spanish-omelette", "name": "Tortilla de patatas", "vegetarian": False} in found
    chickpeas = home.get("/api/v1/week/plates", params={"q": "garbanzos"}).json()
    assert chickpeas[0]["name"] == "Potaje de garbanzos"
    vegetarian = [
        one for one in home.get("/api/v1/week/plates", params={"q": "alubias"}).json() if one["kind"] == "dish"
    ]
    assert vegetarian == [
        {"kind": "dish", "id": "hake-in-green-sauce", "name": "Alubias blancas en salsa verde", "vegetarian": True}
    ]


@pytest.mark.parametrize(
    ("said", "status"),
    [
        ({}, 422),
        ({"plate": "paella", "text": "paella"}, 422),
        ({"text": "   "}, 422),
        ({"text": "x" * 81}, 422),
        ({"plate": "unicorn"}, 404),
        ({"dish": "unicorn"}, 404),
        ({"plate": "paella", "days_ago": 7}, 422),
        ({"plate": "paella", "servings": 0}, 422),
    ],
)
def test_a_meal_that_makes_no_sense_is_refused(home: TestClient, said: dict[str, Any], status: int) -> None:
    assert home.post("/api/v1/week/meals", json=said).status_code == status


def test_the_week_is_the_owner_s_alone(make_client: MakeClient) -> None:
    stranger = make_client(signed_in=False)
    assert stranger.get("/api/v1/week").status_code == 401
    assert stranger.post("/api/v1/week/meals", json={"plate": "paella"}).status_code == 401
