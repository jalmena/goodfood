from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from conftest import GUEST, HOST, MakeClient, believed
from goodfood import pantry, shopping
from goodfood.catalogue import Catalogue, load_catalogue
from goodfood.diners import Diner, Table, at_table, version_for
from goodfood.menu import Menu, compose, days_for
from goodfood.recipes import Library, load_library
from goodfood.standins import load_stand_ins

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime(2026, 12, 1, 12, tzinfo=MADRID)
#: A Tuesday in August, when little is in season, so a dish's reason is easy to tell.
SUMMER = date(2026, 8, 4)
#: Somebody who eats a portion and a half, and a guest who eats no animal food at all.
BIG = HOST.model_copy(update={"appetite": 1.5, "goal": "gain"})
VEGAN = Diner(id=UUID(int=3), kind="guest", name="Pau", diet="vegan")


@pytest.fixture(scope="module")
def foods() -> Catalogue:
    return load_catalogue()


@pytest.fixture(scope="module")
def library(foods: Catalogue) -> Library:
    return load_library(foods)


def the_menu(foods: Catalogue, library: Library, stock: dict[str, Any], diners: list[Diner], *eating: Diner) -> Menu:
    return compose(
        library=library,
        catalogue=foods,
        beliefs=believed(foods, stock, SUMMER),
        today=SUMMER,
        diners=diners,
        eating=[guest.id for guest in eating],
        stand_ins=load_stand_ins(foods),
    )


def names(menu: Menu) -> list[str]:
    return [dish.name for dish in menu.dishes]


# The table.


def test_a_table_eats_what_each_of_them_eats() -> None:
    alone, with_a_guest = Table(BIG), Table(BIG, (GUEST,))
    assert alone.portions(1) == 1.5  # a meal of somebody who eats a portion and a half
    assert alone.portions(3) == 4.5  # three meals cooked at once are three of their own
    assert (with_a_guest.seats(1), with_a_guest.portions(2)) == (2, 2.5)  # one meal each: a portion and a half, and one
    assert with_a_guest.portions(3) == 4.0  # a third meal is the owner's again
    assert with_a_guest.portions(1) == 1.5  # and one meal alone is the owner's


def test_a_table_eats_as_its_strictest_diner_and_avoids_what_anybody_does(foods: Catalogue) -> None:
    allergic = HOST.model_copy(update={"allergies": ("fish",), "dislikes": ("chard",)})
    table = at_table([allergic, GUEST, VEGAN])
    assert table.diet == "vegan" and table.allergens == frozenset({"fish"}) and table.dislikes == frozenset({"chard"})
    avoid = at_table([allergic, GUEST, VEGAN], [GUEST.id]).avoid(foods)  # only the vegetarian eats today
    assert {"hake", "canned-tuna", "chicken-breast", "chard"} <= avoid  # fish by allergy and by diet, meat, a dislike
    assert not {"egg", "milk", "chickpeas"} & avoid  # a vegetarian eats those, and the vegan stayed at home
    assert at_table([HOST, GUEST], []).diet == "omnivore"  # a guest who does not eat today does not count


def test_a_dish_comes_in_the_version_the_table_can_eat(foods: Catalogue, library: Library) -> None:
    def version(dish: str, *diners: Diner) -> bool | None:
        return version_for(library[dish], Table(diners[0], diners[1:]).avoid(foods))

    assert version("hake-in-green-sauce", HOST) is False  # as it is written
    assert version("hake-in-green-sauce", HOST, GUEST) is True  # with white beans
    assert version("hake-in-green-sauce", HOST.model_copy(update={"diet": "pescatarian"})) is False
    assert version("roast-chicken-with-potatoes", HOST.model_copy(update={"diet": "pescatarian"})) is True
    assert version("chard-with-egg", HOST, VEGAN) is None  # eggs, and no version without them
    assert version("chickpeas-with-spinach", HOST, VEGAN) is False  # vegan as it is written


# On the menu.


def test_a_diner_s_way_of_eating_is_a_limit_on_the_menu(foods: Catalogue, library: Library) -> None:
    stock = {"hake": (400, 3), "vegetable-stock": 1000, "frozen-peas": 1000, "white-beans": 400}
    stock |= {"chard": 500, "egg": 12, "onion": 6, "chickpeas": 400, "spinach": 300, "crushed-tomato": 400}

    assert "Merluza en salsa verde" in names(the_menu(foods, library, stock, [HOST, GUEST]))
    with_ana = the_menu(foods, library, stock, [HOST, GUEST], GUEST)
    assert "Alubias blancas en salsa verde" in names(with_ana) and all(dish.vegetarian for dish in with_ana.dishes)
    assert [(seat.name, seat.eats) for seat in with_ana.diners] == [("Ana", True)]

    with_pau = names(the_menu(foods, library, stock, [HOST, VEGAN], VEGAN))
    assert "Garbanzos con espinacas" in with_pau and "Acelgas rehogadas con huevo" not in with_pau


def test_an_allergy_keeps_a_dish_and_a_stand_in_off_the_table(foods: Catalogue, library: Library) -> None:
    stock = {"hake": (400, 3), "vegetable-stock": 1000, "frozen-peas": 1000, "white-beans": 400}
    no_fish = HOST.model_copy(update={"allergies": ("fish",)})
    menu = names(the_menu(foods, library, stock, [no_fish]))
    assert "Merluza en salsa verde" not in menu and "Alubias blancas en salsa verde" in menu

    # Chard would stand in for the spinach, for anybody but somebody who will not eat chard.
    greens = {"chickpeas": 400, "chard": 500, "crushed-tomato": 400, "egg": 12, "onion": 6}
    fussy = HOST.model_copy(update={"dislikes": ("chard",)})
    plain = the_menu(foods, library, greens, [HOST])
    picky = the_menu(foods, library, greens, [fussy])
    assert next(dish for dish in plain.dishes if dish.id == "chickpeas-with-spinach").missing == []
    assert next(dish for dish in picky.dishes if dish.id == "chickpeas-with-spinach").missing == ["espinacas"]
    assert "Acelgas rehogadas con huevo" in names(plain) and "Acelgas rehogadas con huevo" not in names(picky)


def test_somebody_who_eats_more_needs_more_at_home(foods: Catalogue, library: Library) -> None:
    stock = {"red-lentils": 100, "spinach": 300, "crushed-tomato": 400, "basmati-rice": 1000, "onion": 3, "lemon": 2}
    plain = next(dish for dish in the_menu(foods, library, stock, [HOST]).dishes if dish.id == "red-lentil-dal")
    big = next(dish for dish in the_menu(foods, library, stock, [BIG]).dishes if dish.id == "red-lentil-dal")
    assert plain.missing == [] and big.missing == [
        "lentejas rojas"
    ]  # 80 g a portion: 100 g is not a portion and a half

    chickpeas = believed(foods, {"chickpeas": 400, "spinach": 300, "crushed-tomato": 400}, SUMMER)
    dishes = [library["chickpeas-with-spinach"]]
    assert days_for(HOST, dishes, foods, chickpeas)[0] == 1  # two meals: a day
    assert days_for(BIG, dishes, foods, chickpeas)[0] == 0  # one meal and a third of another


def test_the_menu_says_how_many_meals_and_portions_it_weighed(foods: Catalogue, library: Library) -> None:
    stock = {"chickpeas": 400, "spinach": 300, "crushed-tomato": 400}
    assert (
        the_menu(foods, library, stock, [BIG, GUEST]).meals,
        the_menu(foods, library, stock, [BIG, GUEST]).portions,
    ) == (
        1,
        1.5,
    )
    together = the_menu(foods, library, stock, [BIG, GUEST], GUEST)
    assert (together.meals, together.portions, together.guest, together.guest_eats) == (2, 2.5, "Ana", True)
    assert the_menu(foods, library, stock, [HOST]).diners == []  # a home with no guests has nobody to switch on


# On the shopping list.


def test_the_list_is_made_for_what_the_owner_eats_and_how_much(db: Session, foods: Catalogue, library: Library) -> None:
    pantry.saw(db, foods["macaroni"], NOW, level="some")
    hake = Library([library["hake-in-green-sauce"]])

    def listed(*diners: Diner) -> dict[str, Any]:
        made = shopping.look(db, hake, foods, NOW, MADRID, diners=diners)
        return {line.key: line for line in made.lines}

    assert listed(HOST)["hake"].reads == "400 g"  # a day of plain meals is the recipe as it is written
    assert listed(BIG)["hake"].reads == "800 g"  # a day of bigger ones takes 600 g, which is two trays
    assert "guest" not in {line.why for line in listed(HOST).values()}  # nobody to keep a jar for
    assert listed(HOST, GUEST)["white-beans"].reason == "Por si viene Ana"  # what this dish is made vegetarian with

    no_fish = listed(HOST.model_copy(update={"allergies": ("fish",)}))
    assert "hake" not in no_fish and no_fish["white-beans"].reads == "400 g"  # the same dish, as they can eat it


# The profiles.


@pytest.fixture
def home(make_client: MakeClient) -> TestClient:
    return make_client(clock=lambda: NOW, timezone="Europe/Madrid", sample_guest="Luz")


def diners(home: TestClient) -> list[dict[str, Any]]:
    people: list[dict[str, Any]] = home.get("/api/v1/diners").json()
    return people


def test_a_home_starts_with_its_owner_and_the_guest_it_was_started_with(
    home: TestClient, make_client: MakeClient
) -> None:
    owner, guest = diners(home)
    assert (owner["kind"], owner["name"], owner["diet"], owner["appetite"], owner["goal"]) == (
        "owner",
        "Ana",  # the name the account was claimed with
        "omnivore",
        1.0,
        "health",
    )
    assert (guest["kind"], guest["name"], guest["diet"]) == ("guest", "Luz", "vegetarian")
    assert [one["id"] for one in diners(home)] == [owner["id"], guest["id"]]  # asking again makes nobody new


def test_a_home_started_with_no_guest_has_only_its_owner(make_client: MakeClient) -> None:
    alone = make_client()
    assert [one["kind"] for one in alone.get("/api/v1/diners").json()] == ["owner"]
    menu = alone.get("/api/v1/menu").json()
    assert (menu["diners"], menu["guest"], menu["guest_eats"]) == ([], "", False)


def test_the_owner_says_how_each_diner_eats(home: TestClient) -> None:
    owner, guest = diners(home)
    said = {"name": "Ana", "diet": "omnivore", "appetite": 1.5, "goal": "gain", "allergies": [], "dislikes": []}
    changed = home.put(f"/api/v1/diners/{owner['id']}", json=said)
    assert changed.status_code == 200 and (changed.json()["appetite"], changed.json()["goal"]) == (1.5, "gain")

    pau = {"name": " Pau ", "diet": "vegan", "appetite": 0.75, "goal": "lose", "allergies": ["nuts"]}
    added = home.post("/api/v1/diners", json=pau | {"dislikes": ["coriander"]})
    assert added.status_code == 200
    assert (added.json()["kind"], added.json()["name"], added.json()["dislikes"]) == ("guest", "Pau", ["coriander"])
    assert [one["name"] for one in diners(home)] == ["Ana", "Luz", "Pau"]

    assert home.delete(f"/api/v1/diners/{guest['id']}").status_code == 204
    assert [one["name"] for one in diners(home)] == ["Ana", "Pau"]
    assert home.delete(f"/api/v1/diners/{owner['id']}").status_code == 409  # the owner stays
    assert home.delete(f"/api/v1/diners/{guest['id']}").status_code == 404  # already gone


@pytest.mark.parametrize(
    "wrong",
    [
        {"name": "  "},
        {"name": "x" * 41},
        {"name": "Pau", "appetite": 1.3},
        {"name": "Pau", "diet": "carnivore"},
        {"name": "Pau", "goal": "win"},
        {"name": "Pau", "allergies": ["cats"]},
        {"name": "Pau", "allergies": ["nuts", "nuts"]},
        {"name": "Pau", "dislikes": ["unicorn"]},
    ],
)
def test_a_profile_that_makes_no_sense_is_refused(home: TestClient, wrong: dict[str, Any]) -> None:
    assert home.post("/api/v1/diners", json=wrong).status_code == 422
    assert home.put(f"/api/v1/diners/{uuid4()}", json={"name": "Pau"}).status_code == 404


def test_the_profiles_are_the_owner_s_alone(make_client: MakeClient) -> None:
    assert make_client(signed_in=False).get("/api/v1/diners").status_code == 401


# What the profiles change at the table.


def page(home: TestClient, dish: str, **params: Any) -> dict[str, Any]:
    answer = home.get(f"/api/v1/dishes/{dish}", params=params)
    assert answer.status_code == 200, answer.text
    read: dict[str, Any] = answer.json()
    return read


def test_a_dish_opens_for_those_who_eat_each_at_their_own_size(home: TestClient) -> None:
    owner, guest = diners(home)
    home.put(f"/api/v1/diners/{owner['id']}", json={"name": "Ana", "appetite": 1.5, "goal": "gain"})

    alone = page(home, "hake-in-green-sauce")
    assert (alone["portions"], alone["sized"], alone["name"]) == (
        1,
        "Cuento para ti ración y media",
        "Merluza en salsa verde",
    )
    assert alone["ingredients"][0]["text"] == "300 g de merluza, en lomos, con su piel"  # 200 g a portion

    together = page(home, "hake-in-green-sauce", guests=guest["id"])  # the guest eats no fish: the other version
    assert (together["portions"], together["name"]) == (2, "Alubias blancas en salsa verde")
    assert together["ingredients"][0]["text"] == "500 g de alubias blancas cocidas, escurridas y enjuagadas"

    assert page(home, "hake-in-green-sauce", portions=2)["ingredients"][0]["text"].startswith("600 g de merluza")


def test_cooking_takes_what_the_table_ate(home: TestClient) -> None:
    def at_home(food: str) -> float:
        pantry_now = home.get("/api/v1/pantry").json()
        return next((item["belief"]["amount"] for item in pantry_now if item["food"]["id"] == food), 0.0)

    owner, guest = diners(home)
    home.put(f"/api/v1/diners/{owner['id']}", json={"name": "Ana", "appetite": 1.5})
    home.post("/api/v1/pantry/hake/bought", json={"amount": 400})
    home.post("/api/v1/pantry/white-beans/bought", json={"amount": 800})

    assert home.post("/api/v1/dishes/hake-in-green-sauce/cooked", json={}).status_code == 200
    assert at_home("hake") == 100  # a meal of a portion and a half: 300 g

    assert home.post("/api/v1/dishes/hake-in-green-sauce/cooked", json={"guests": [guest["id"]]}).status_code == 200
    assert (at_home("hake"), at_home("white-beans")) == (100, 300)  # the two of them ate beans: 500 g


def test_what_somebody_is_allergic_to_does_not_stand_in(home: TestClient) -> None:
    owner, _ = diners(home)
    home.post(
        "/api/v1/pantry/review",
        json={"seen": [{"food_id": "oats", "level": "some"}, {"food_id": "soy-drink", "level": "some"}]},
    )
    assert "leche de soja" in page(home, "overnight-oats")["ingredients"][1]["instead"]

    home.put(f"/api/v1/diners/{owner['id']}", json={"name": "Ana", "allergies": ["soy"]})
    milk = page(home, "overnight-oats")["ingredients"][1]
    assert (milk["food_id"], milk["have"], milk["instead"]) == ("milk", "none", None)


def test_the_menu_is_for_whoever_eats_today(home: TestClient) -> None:
    _, guest = diners(home)
    seen = [{"food_id": food, "level": "plenty"} for food in ("chickpeas", "spinach", "crushed-tomato", "macaroni")]
    seen += [{"food_id": food, "level": "some"} for food in ("canned-tuna", "fried-tomato", "onion")]
    home.post("/api/v1/pantry/review", json={"seen": seen})

    alone = home.get("/api/v1/menu").json()
    assert alone["diners"] == [{"id": guest["id"], "name": "Luz", "eats": False}] and alone["meals"] == 1
    assert "Macarrones con atún y tomate" in [dish["name"] for dish in alone["dishes"]]

    for asked in ({"guests": guest["id"]}, {"guest": "true"}):  # by name, and as an older page still asks
        together = home.get("/api/v1/menu", params=asked).json()
        assert together["diners"][0]["eats"] is True and together["meals"] == 2
        assert "Macarrones con garbanzos y tomate" in [dish["name"] for dish in together["dishes"]]
        assert all(dish["vegetarian"] for dish in together["dishes"])


# A guest for one day.


class Clock:
    """A clock a test moves."""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def test_a_guest_added_for_today_sits_at_the_menu_and_is_gone_tomorrow(make_client: MakeClient) -> None:
    clock = Clock(datetime(2026, 12, 1, 21, 30, tzinfo=MADRID))
    home = make_client(clock=clock, timezone="Europe/Madrid")

    added = home.post("/api/v1/diners", json={"name": "Pau", "diet": "vegetarian", "just_today": True})
    assert added.status_code == 200 and added.json()["only_on"] == "2026-12-01"
    assert [one["name"] for one in diners(home)] == ["Ana", "Pau"]
    assert [seat["name"] for seat in home.get("/api/v1/menu").json()["diners"]] == ["Pau"]

    clock.now = datetime(2026, 12, 1, 23, 59, tzinfo=MADRID)
    assert [one["name"] for one in diners(home)] == ["Ana", "Pau"]  # the day is the household's, to its last minute
    clock.now = datetime(2026, 12, 2, 0, 1, tzinfo=MADRID)
    assert [one["name"] for one in diners(home)] == ["Ana"]
    assert home.get("/api/v1/menu").json()["diners"] == []


def test_a_guest_for_a_day_who_turns_out_to_come_often_is_kept(make_client: MakeClient) -> None:
    clock = Clock(NOW)
    home = make_client(clock=clock, timezone="Europe/Madrid")
    pau = home.post("/api/v1/diners", json={"name": "Pau", "just_today": True}).json()

    renamed = home.put(f"/api/v1/diners/{pau['id']}", json={"name": "Pau", "diet": "vegan"})
    assert renamed.json()["only_on"] == "2026-12-01"  # what a change does not mention stays as it was

    kept = home.put(f"/api/v1/diners/{pau['id']}", json={"name": "Pau", "diet": "vegan", "just_today": False})
    assert kept.status_code == 200 and kept.json()["only_on"] is None
    clock.now = datetime(2026, 12, 9, 12, tzinfo=MADRID)
    assert [one["name"] for one in diners(home)] == ["Ana", "Pau"]

    again = home.put(f"/api/v1/diners/{pau['id']}", json={"name": "Pau", "just_today": True})
    assert again.json()["only_on"] == "2026-12-09"  # and somebody who came often can come for one last day


def test_the_owner_is_not_here_for_a_day(home: TestClient) -> None:
    owner, _ = diners(home)
    refused = home.put(f"/api/v1/diners/{owner['id']}", json={"name": "Ana", "just_today": True})
    assert refused.status_code == 409
    assert diners(home)[0]["only_on"] is None


def test_guests_who_came_for_a_day_do_not_fill_the_home(make_client: MakeClient) -> None:
    clock = Clock(NOW)
    home = make_client(clock=clock, timezone="Europe/Madrid")
    for number in range(8):
        assert home.post("/api/v1/diners", json={"name": f"Guest {number}", "just_today": True}).status_code == 200
    assert home.post("/api/v1/diners", json={"name": "One more"}).status_code == 409

    clock.now = datetime(2026, 12, 2, 12, tzinfo=MADRID)
    assert home.post("/api/v1/diners", json={"name": "One more"}).status_code == 200
