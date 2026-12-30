"""The protein the catalogue gives a food is read here again from the table it says it came from.

The columns goodfood uses of the ANSES-CIQUAL table are kept beside the backend, in sources/ciqual/, with the
script that took them from the workbook. Each food names the food of the table it was read from, so the
claim is one anybody can run.
"""

import csv
import re
from pathlib import Path

import pytest

from goodfood.catalogue import load_catalogue
from goodfood.plates import load_plates

CIQUAL = Path(__file__).resolve().parents[1] / "sources" / "ciqual" / "ciqual-2020.csv"


@pytest.fixture(scope="module")
def table() -> dict[int, dict[str, str]]:
    # The workbook lists wheat bran twice, the second time under another subgroup and with no values: the
    # row that says something is the one kept.
    foods: dict[int, dict[str, str]] = {}
    with CIQUAL.open(encoding="utf-8") as lines:
        for row in csv.DictReader(lines):
            if int(row["code"]) not in foods or row["protein"]:
                foods[int(row["code"])] = row
    return foods


def test_the_extract_is_the_whole_table(table: dict[int, dict[str, str]]) -> None:
    with CIQUAL.open(encoding="utf-8") as lines:
        assert sum(1 for _ in lines) == 3187  # a header, and the 3186 rows of the workbook
    assert len(table) == 3185  # which are the 3185 foods its documentation speaks of
    assert table[22000]["name"] == "Egg, raw" and table[22000]["protein"] == "12,7"
    assert table[9621]["protein"] == "15,4"
    # Values are kept as the table writes them: a hyphen is a value nobody knows, and is not a zero.
    assert any(row["protein"] == "-" for row in table.values())


def test_every_protein_in_the_catalogue_is_the_one_the_table_gives(table: dict[int, dict[str, str]]) -> None:
    checked = 0
    for food in load_catalogue():
        if food.ciqual is None:
            assert food.protein_g is None, food.id
            continue
        written = table[food.ciqual]["protein"]
        assert re.fullmatch(r"\d+(,\d+)?", written), (food.id, written)  # a plain figure, not "traces" or "< 0,5"
        assert food.protein_g == float(written.replace(",", ".")), (food.id, table[food.ciqual]["name"])
        checked += 1
    assert checked >= 90


def test_every_plate_read_whole_from_the_table_has_the_protein_the_table_gives(
    table: dict[int, dict[str, str]],
) -> None:
    checked = 0
    for plate in load_plates(load_catalogue()):
        if plate.ciqual is not None:
            written = table[plate.ciqual]["protein"]
            assert plate.protein_g == float(written.replace(",", ".")), (plate.id, table[plate.ciqual]["name"])
            checked += 1
    assert checked >= 20
    assert table[25031]["name"] == "Paëlla" and table[22510]["name"].startswith("Spanish-style tortilla")


def test_the_food_of_the_table_is_the_food_as_it_is_bought(table: dict[int, dict[str, str]]) -> None:
    foods = load_catalogue()
    named = {
        food_id: table[foods[food_id].ciqual or 0]["name"] for food_id in ("chicken-breast", "macaroni", "chickpeas")
    }
    assert named == {
        "chicken-breast": "Chicken, breast, without skin, raw",
        "macaroni": "Dried pasta, raw",
        "chickpeas": "Chick pea, canned, drained",
    }
    # Every food a dish can be built around has its protein: the week counts on it.
    assert [food.id for food in foods if food.protein and food.protein_g is None] == []
    # Nothing but an egg is weighed with a part nobody eats, for now.
    assert {food.id: food.edible for food in foods if food.edible != 1} == {"egg": 0.88}


def test_a_food_says_its_protein_and_where_it_was_read_together(tmp_path: Path) -> None:
    lone = (
        '[x]\nname = "x"\narticle = "el"\ngroup = "grain"\nplace = "pantry"\nunit = "g"\npack = 100\nprotein_g = 10\n'
    )
    path = tmp_path / "foods.toml"
    path.write_text(lone, encoding="utf-8")
    with pytest.raises(ValueError, match="comes with the food of the table"):
        load_catalogue(path)
