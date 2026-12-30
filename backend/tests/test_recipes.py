import re
from pathlib import Path

import pytest

from goodfood.catalogue import Catalogue, load_catalogue
from goodfood.recipes import Recipe, diet_of, load_library, needed, read_recipe

DAL = """
name = "Dal de lentejas rojas"
family = "indian"
serves = 2
hands_on = 10
total = 30
needs = ["hob"]

[[ingredients]]
food = "red-lentils"
amount = 160
unit = "g"
role = "main"

[[ingredients]]
food = "garlic"
amount = 10
unit = "g"
role = "seasoning"
shown = { amount = 2, one = "diente de ajo", many = "dientes de ajo" }

[[ingredients]]
food = "salt"
text = "sal"

[[steps]]
text = "Cuece las lentejas."
"""

ROAST = """
name = "Pollo asado con limón"
family = "spanish"
serves = 2
hands_on = 10
total = 45
needs = ["forced-air"]

[[ingredients]]
food = "chicken-thigh"
amount = 500
unit = "g"
role = "main"

[[ingredients]]
food = "lemon"
amount = 1
unit = "piece"

[[steps]]
text = "Asa el pollo."
program = { mode = "forced-air", temperature = 200, minutes = 30, preheat = true }

[vegetarian]
name = "Garbanzos asados con limón"

[[vegetarian.swaps]]
out = "chicken-thigh"
into = [{ food = "chickpeas", amount = 400, unit = "g", role = "main" }]
"""


@pytest.fixture(scope="module")
def foods() -> Catalogue:
    return load_catalogue()


def read(text: str, foods: Catalogue, recipe_id: str = "dish") -> Recipe:
    return read_recipe(recipe_id, text, foods)


def test_a_recipe_is_read_and_knows_who_can_eat_it(foods: Catalogue) -> None:
    dal = read(DAL, foods)
    assert (dal.name, dal.serves, dal.hands_on, dal.total) == ("Dal de lentejas rojas", 2, 10, 30)
    assert diet_of(dal.version(), foods) == "vegan"
    assert dal.vegetarian is None and len(dal.versions()) == 1


def test_a_dish_with_meat_carries_its_vegetarian_version(foods: Catalogue) -> None:
    roast = read(ROAST, foods)
    assert diet_of(roast.version(), foods) == "omnivore"

    vegetarian = roast.version(vegetarian=True)
    assert vegetarian.name == "Garbanzos asados con limón"
    assert [ingredient.food for ingredient in vegetarian.ingredients] == ["chickpeas", "lemon"]
    assert diet_of(vegetarian, foods) == "vegan"
    assert vegetarian.steps == roast.steps  # the method does not change, so the steps are the same


def test_asking_for_the_vegetarian_version_of_a_vegetarian_dish_gives_the_dish(foods: Catalogue) -> None:
    dal = read(DAL, foods)
    assert dal.version(vegetarian=True) == dal.version()


def test_what_a_dish_takes_from_the_pantry_is_counted_in_each_food_s_own_unit(foods: Catalogue) -> None:
    dal = read(DAL, foods)
    takes = needed(dal.version(), portions=2, serves=dal.serves, catalogue=foods)
    assert takes == {
        "red-lentils": 160,
        "garlic": 0.2,
    }  # ten grams of garlic are a fifth of a head; salt is not counted

    one = needed(dal.version(), portions=1, serves=dal.serves, catalogue=foods)
    assert one == {"red-lentils": 80, "garlic": 0.1}


@pytest.mark.parametrize(
    ("change", "wrong", "complaint"),
    [
        ('food = "red-lentils"', 'food = "moon-dust"', "not in the catalogue"),
        ('amount = 160\nunit = "g"', 'amount = 160\nunit = "ml"', "counted in g"),
        ('amount = 160\nunit = "g"', "amount = 160", "comes with its unit"),
        (
            'amount = 160\nunit = "g"',
            'text = "lentejas"',
            "needs an amount",
        ),  # only staples and seasoning go unmeasured
        ("hands_on = 10", "hands_on = 40", "longer than the whole dish"),
        ("hands_on = 10", "hands_on = 20", "15 minutes"),
        ('role = "main"', 'role = "side"', "main ingredient"),
        ('family = "indian"', 'family = "martian"', "family"),
        ('family = "indian"\n', "", "which family of cuisine"),
        ('needs = ["hob"]', 'needs = ["hob"]\ncolour = "red"', "colour"),
        ('text = "Cuece las lentejas."', 'text = ""', "steps"),
    ],
)
def test_a_recipe_with_a_mistake_is_refused_and_says_why(
    foods: Catalogue, change: str, wrong: str, complaint: str
) -> None:
    assert change in DAL
    with pytest.raises(ValueError, match="'dish' is not right") as refusal:
        read(DAL.replace(change, wrong, 1), foods)
    assert complaint in str(refusal.value)


@pytest.mark.parametrize(
    ("change", "wrong", "complaint"),
    [
        ("temperature = 200", "temperature = 220", "from 40 to 200"),
        ("temperature = 200", "temperature = 182", "steps of 5"),
        ("preheat = true", "preheat = false", "always preheated"),
        ("minutes = 30", "minutes = 120", "minutes"),
        ('needs = ["forced-air"]', 'needs = ["hob"]', "does not say it needs"),
        ('mode = "forced-air", temperature = 200', 'mode = "microwave", temperature = 200', "only forced air"),
        ('mode = "forced-air", temperature = 200', 'mode = "crisp", power = 350', "only a microwave programme"),
        ('out = "chicken-thigh"', 'out = "salmon"', "does not have"),
        ('food = "chickpeas"', 'food = "hake"', "still has meat or fish"),
    ],
)
def test_a_recipe_cannot_ask_the_oven_or_its_vegetarian_version_for_the_impossible(
    foods: Catalogue, change: str, wrong: str, complaint: str
) -> None:
    assert change in ROAST
    with pytest.raises(ValueError) as refusal:
        read(ROAST.replace(change, wrong, 1), foods)
    assert complaint in str(refusal.value)


def test_a_dish_with_meat_and_no_vegetarian_version_is_refused(foods: Catalogue) -> None:
    with pytest.raises(ValueError, match="needs its vegetarian version"):
        read(ROAST[: ROAST.index("[vegetarian]")], foods)


def test_a_vegetarian_dish_needs_no_vegetarian_version(foods: Catalogue) -> None:
    extra = DAL + '\n[vegetarian]\nname = "Otro dal"\n\n[[vegetarian.swaps]]\nout = "garlic"\n'
    with pytest.raises(ValueError, match="needs no vegetarian version"):
        read(extra, foods)


def test_a_longer_dish_is_allowed_on_a_weekend(foods: Catalogue) -> None:
    slow = DAL.replace("hands_on = 10", "hands_on = 25\nweekend = true")
    assert read(slow, foods).weekend


def test_a_library_is_read_from_a_folder_and_two_dishes_cannot_share_a_name(tmp_path: Path, foods: Catalogue) -> None:
    (tmp_path / "dal.toml").write_text(DAL, encoding="utf-8")
    (tmp_path / "roast.toml").write_text(ROAST, encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a recipe", encoding="utf-8")
    library = load_library(foods, tmp_path)
    assert sorted(recipe.id for recipe in library) == ["dal", "roast"]
    assert library["dal"].name == "Dal de lentejas rojas" and "paella" not in library

    (tmp_path / "again.toml").write_text(DAL, encoding="utf-8")
    with pytest.raises(ValueError, match="share a name"):
        load_library(foods, tmp_path)


# The library that ships.


def test_the_library_that_ships_is_right(foods: Catalogue) -> None:
    library = load_library(foods)
    dishes = [recipe for recipe in library if recipe.meal == "main"]
    assert len(dishes) >= 10 and len(library) - len(dishes) >= 2  # ten dishes and two breakfasts to begin with
    assert {recipe.family for recipe in dishes} == {"spanish", "asian", "indian", "latin"}
    for recipe in library:
        assert recipe.technique is None or len(recipe.technique) < 400, recipe.id
        for version in recipe.versions():
            assert needed(version, recipe.serves, recipe.serves, foods), recipe.id


def test_a_step_names_no_amount_that_changes_with_the_portions(foods: Catalogue) -> None:
    # The page scales the list of ingredients and leaves the steps as written: a step that said "300 ml de agua"
    # would drown the rice of somebody cooking for one. Amounts live in the list; a step gives a proportion.
    for recipe in load_library(foods):
        for version in recipe.versions():
            for step in version.steps:
                assert not re.search(r"\d\s?(ml|g|kg|l)\b", step.text), (recipe.id, step.text)


def test_a_breakfast_belongs_to_no_cuisine_in_particular(foods: Catalogue) -> None:
    porridge = DAL.replace('family = "indian"', 'meal = "breakfast"')
    assert read(porridge, foods).family is None
