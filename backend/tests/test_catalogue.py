import unicodedata
from pathlib import Path

import pytest

from conftest import MakeClient
from goodfood.catalogue import Food, alphabetical, fold, load_catalogue

GOOD = """
[artichoke]
name = "alcachofas"
article = "las"
group = "vegetable"
place = "fridge"
keeps = 7
unit = "piece"
piece = 150
one = "alcachofa"
many = "alcachofas"
pack = 6
season = [11, 12, 1, 2, 3, 4]

[hake]
name = "merluza"
article = "la"
group = "fish"
place = "fridge"
keeps = 2
freezes = 180
unit = "g"
pack = 400
contains = ["fish"]
diet = "pescatarian"
protein = true
source = "fda"

[chicken-breast]
name = "pechuga de pollo"
article = "la"
group = "meat"
place = "fridge"
keeps = 2
unit = "g"
pack = 500
diet = "omnivore"
protein = true

[broccoli]
name = "brócoli"
article = "el"
group = "vegetable"
place = "fridge"
keeps = 5
unit = "piece"
piece = 400
one = "brócoli"
many = "brócolis"
pack = 1

[salt]
name = "sal"
article = "la"
group = "condiment"
place = "pantry"
unit = "g"
pack = 1000
staple = true
"""


def catalogue_from(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "foods.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_catalogue_is_read_from_its_file(tmp_path: Path) -> None:
    catalogue = load_catalogue(catalogue_from(tmp_path, GOOD))
    assert len(catalogue) == 5
    assert "hake" in catalogue and "unicorn" not in catalogue
    assert catalogue["salt"].keeps is None  # it does not spoil in any time that matters
    assert catalogue["hake"].source == "fda" and catalogue["artichoke"].source is None


def test_the_article_says_whether_a_food_is_spoken_of_in_the_plural(tmp_path: Path) -> None:
    catalogue = load_catalogue(catalogue_from(tmp_path, GOOD))
    assert catalogue["artichoke"].plural  # "las alcachofas llevan cuatro días"
    assert not catalogue["hake"].plural  # "la merluza es de hoy"


def test_a_food_knows_who_can_eat_it(tmp_path: Path) -> None:
    catalogue = load_catalogue(catalogue_from(tmp_path, GOOD))
    assert catalogue["artichoke"].suits("vegan")
    assert catalogue["hake"].suits("pescatarian") and catalogue["hake"].suits("omnivore")
    assert not catalogue["hake"].suits("vegetarian")
    assert not catalogue["chicken-breast"].suits("pescatarian")


def test_a_food_knows_its_season(tmp_path: Path) -> None:
    artichoke = load_catalogue(catalogue_from(tmp_path, GOOD))["artichoke"]
    assert artichoke.in_season(1) and not artichoke.in_season(7)


@pytest.mark.parametrize(
    ("change", "complaint"),
    [
        ('unit = "piece"\npiece = 150', 'unit = "piece"'),  # a piece with no weight
        ('unit = "piece"\npiece = 150', 'unit = "g"\npiece = 150'),  # a weight on food that is not counted
        ("season = [11, 12, 1, 2, 3, 4]", "season = [11, 12, 13]"),
        ("season = [11, 12, 1, 2, 3, 4]", "season = [1, 1]"),
        ("keeps = 7", "keeps = 0"),
        ('group = "vegetable"\nplace = "fridge"\nkeeps = 7', 'group = "thistle"\nplace = "fridge"\nkeeps = 7'),
        ('article = "las"', 'article = "les"'),
        ('article = "las"', 'article = "las"\ncolour = "green"'),  # a field that does not exist
        ('article = "las"', 'article = "las"\ncontains = ["gluten", "gluten"]'),
        ('article = "las"', 'article = "las"\ncontains = ["kryptonite"]'),
    ],
)
def test_a_catalogue_with_a_mistake_is_refused_and_the_food_is_named(
    tmp_path: Path, change: str, complaint: str
) -> None:
    assert change in GOOD
    with pytest.raises(ValueError, match="artichoke"):
        load_catalogue(catalogue_from(tmp_path, GOOD.replace(change, complaint, 1)))


def test_an_id_is_lower_case_words_joined_by_hyphens(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Hake"):
        load_catalogue(catalogue_from(tmp_path, GOOD.replace("[hake]", "[Hake]")))


def test_a_source_needs_a_shelf_life_to_vouch_for(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="salt"):
        load_catalogue(catalogue_from(tmp_path, GOOD.replace("staple = true", 'staple = true\nsource = "fda"')))


def test_two_foods_cannot_share_a_name(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="share a name"):
        load_catalogue(catalogue_from(tmp_path, GOOD.replace('name = "sal"', 'name = "Merluza"')))


def test_search_ignores_case_and_accents_and_puts_first_the_names_that_begin_with_it(tmp_path: Path) -> None:
    catalogue = load_catalogue(catalogue_from(tmp_path, GOOD))
    assert fold("  Brócoli ") == "brocoli"
    assert [food.id for food in catalogue.search("BROC")] == ["broccoli"]
    assert [food.id for food in catalogue.search("pollo")] == ["chicken-breast"]  # a later word begins with it
    assert [food.id for food in catalogue.search("al")] == ["artichoke", "salt"]  # "sal" only has it inside
    assert catalogue.search("") == [] and catalogue.search("zzz") == []
    assert len(catalogue.search("a", limit=2)) == 2


# The catalogue that ships.


def test_the_catalogue_that_ships_is_right() -> None:
    catalogue = load_catalogue()
    assert len(catalogue) >= 60


def test_in_the_catalogue_that_ships_what_is_kept_cold_has_a_shelf_life() -> None:
    cold = [food for food in load_catalogue() if food.place in ("fridge", "freezer")]
    assert [food.id for food in cold if food.keeps is None] == []


def test_in_the_catalogue_that_ships_diets_and_allergens_follow_from_what_a_food_is() -> None:
    for food in load_catalogue():
        if food.group == "meat":
            assert food.diet == "omnivore", food.id
        if food.group == "fish":
            assert food.diet == "pescatarian", food.id
            assert set(food.contains) & {"fish", "crustaceans", "molluscs"}, food.id
        if food.group == "egg":
            assert food.diet == "vegetarian" and "eggs" in food.contains, food.id
        if food.group == "dairy":
            assert food.diet == "vegetarian" and "milk" in food.contains, food.id
        if food.staple:
            assert food.season == () and not food.protein, food.id


def test_foods_can_be_searched_over_the_api(make_client: MakeClient) -> None:
    found = make_client().get("/api/v1/foods", params={"q": "alcach"}).json()
    assert [food["id"] for food in found] == ["artichoke"]
    assert found[0]["name"] == "alcachofas" and found[0]["article"] == "las"
    everything = make_client().get("/api/v1/foods").json()  # without a text, all a kitchen is asked about
    assert len(everything) == len(load_catalogue().offered())


def test_in_the_catalogue_that_ships_only_fruit_and_vegetables_have_a_season() -> None:
    catalogue = load_catalogue()
    assert [food.id for food in catalogue if food.season and food.group not in ("fruit", "vegetable")] == []
    assert catalogue["artichoke"].in_season(1) and not catalogue["artichoke"].in_season(8)
    assert catalogue["tomato"].season == ()  # on the market all year, so it gives the menu no signal


# A food can be kept in more than one place, and a household says where it keeps its own.

TWO_PLACES = """
[onion]
name = "cebollas"
article = "las"
group = "vegetable"
place = "pantry"
keeps = 30
freezes = 360
elsewhere = { fridge = 60 }
unit = "piece"
piece = 150
one = "cebolla"
many = "cebollas"
pack = 6
source = "foodkeeper"
source_row = 294

[egg]
name = "huevos"
article = "los"
group = "egg"
place = "fridge"
keeps = 35
unit = "piece"
piece = 60
one = "huevo"
many = "huevos"
pack = 12
contains = ["eggs"]
diet = "vegetarian"

[pasta]
name = "pasta"
retired = true
article = "la"
group = "grain"
place = "pantry"
keeps = 730
unit = "g"
pack = 500
"""


def test_a_food_has_a_shelf_life_for_each_place_it_can_be_kept_in(tmp_path: Path) -> None:
    onion = load_catalogue(catalogue_from(tmp_path, TWO_PLACES))["onion"]
    assert (onion.window("pantry"), onion.window("fridge"), onion.window("freezer")) == (30, 60, 360)
    egg = load_catalogue(catalogue_from(tmp_path, TWO_PLACES))["egg"]
    assert (
        egg.window("pantry") == 35
    )  # the source is silent about eggs out of the fridge: the usual shelf life is taken
    assert egg.window("freezer") is None


def test_a_household_that_keeps_a_food_elsewhere_gets_it_there_with_its_shelf_life(tmp_path: Path) -> None:
    shipped = load_catalogue(catalogue_from(tmp_path, TWO_PLACES))
    ours = shipped.kept({"onion": "fridge", "egg": "fridge", "unicorn": "pantry"})
    onion = ours["onion"]
    assert (onion.place, onion.keeps, onion.usual) == ("fridge", 60, "pantry")
    assert onion.window("pantry") == 30  # going back to the cupboard, it keeps what it kept there
    assert ours["egg"] == shipped["egg"]  # already where it is kept: nothing changes
    assert shipped["onion"].place == "pantry"  # the catalogue that ships is not touched

    frozen = shipped.kept({"onion": "freezer"})["onion"]
    assert (frozen.place, frozen.keeps, frozen.usual) == ("freezer", 360, "pantry")


def test_a_retired_food_is_still_known_and_no_longer_offered(tmp_path: Path) -> None:
    catalogue = load_catalogue(catalogue_from(tmp_path, TWO_PLACES))
    assert "pasta" in catalogue and catalogue["pasta"].retired
    assert [food.id for food in catalogue.offered()] == ["onion", "egg"]
    assert catalogue.search("pasta") == []
    moved = catalogue.kept({"egg": "pantry"})["egg"]  # a moved food remembers the shelf life of where it was
    assert (moved.usual, moved.elsewhere) == ("fridge", {"fridge": 35})


@pytest.mark.parametrize(
    ("change", "wrong"),
    [
        ("elsewhere = { fridge = 60 }", "elsewhere = { pantry = 60 }"),  # its own place
        ("elsewhere = { fridge = 60 }", "elsewhere = { freezer = 60 }"),  # the freezer has `freezes`
        ("elsewhere = { fridge = 60 }", "elsewhere = { fridge = 0 }"),
        ("elsewhere = { fridge = 60 }", "elsewhere = { cellar = 60 }"),
        ('source = "foodkeeper"\nsource_row = 294', ""),  # only what the source says goes there
    ],
)
def test_shelf_lives_elsewhere_follow_the_rules(tmp_path: Path, change: str, wrong: str) -> None:
    assert change in TWO_PLACES
    with pytest.raises(ValueError, match="onion"):
        load_catalogue(catalogue_from(tmp_path, TWO_PLACES.replace(change, wrong, 1)))


def test_names_are_put_in_order_as_spanish_does() -> None:
    names = [
        "zumo",
        "ñora",
        "orégano",
        "nueces",
        "cuscús",
        "cúrcuma",
        "Comino",
        "café",
        "brócoli",
        "azúcar",
        "ajo",
        "piña",
        "pino",
    ]
    assert sorted(names, key=alphabetical) == [
        "ajo",
        "azúcar",
        "brócoli",
        "café",
        "Comino",
        "cúrcuma",
        "cuscús",
        "nueces",
        "ñora",  # after every n
        "orégano",
        "pino",
        "piña",
        "zumo",
    ]


def test_every_food_that_ships_can_be_kept_in_every_place() -> None:
    catalogue = load_catalogue()
    for place in ("fridge", "freezer", "pantry"):
        for food in catalogue.kept(dict.fromkeys((food.id for food in catalogue), place)):
            # What the API answers with when a household says so: it has to be a food the catalogue accepts.
            assert Food.model_validate(food.model_dump()).place == place, food.id


def test_a_name_typed_with_loose_accents_is_put_in_the_same_place() -> None:
    loose = unicodedata.normalize("NFD", "piña")  # the n and its tilde as two characters, as some keyboards send
    assert loose != "piña" and alphabetical(loose) == alphabetical("piña") == alphabetical("PIÑA")
    assert alphabetical("pino") < alphabetical(loose) < alphabetical("pipas")


def test_search_lists_what_it_finds_by_name_too(tmp_path: Path) -> None:
    catalogue = load_catalogue(catalogue_from(tmp_path, GOOD))
    found = [food.name for food in catalogue.search("a")]
    begins = [name for name in found if any(word.startswith("a") for word in fold(name).split())]
    assert found[: len(begins)] == begins == sorted(begins, key=alphabetical)
    assert found[len(begins) :] == sorted(found[len(begins) :], key=alphabetical)


def test_the_whole_list_of_foods_comes_by_name(make_client: MakeClient) -> None:
    names = [food["name"] for food in make_client().get("/api/v1/foods").json()]
    assert names == sorted(names, key=alphabetical)
    assert names[:3] == ["aceite de oliva", "aceitunas", "acelgas"]
