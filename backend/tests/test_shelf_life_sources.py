"""A shelf life the catalogue says was checked against FoodKeeper is worked out again here from the file itself.

The file is kept beside the backend, in sources/foodkeeper/, as it was downloaded. Each food names the product
it was read from, so the claim "checked" is one anybody can run.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from goodfood.catalogue import load_catalogue

FOODKEEPER = Path(__file__).resolve().parents[1] / "sources" / "foodkeeper" / "foodkeeper.json"
#: The catalogue counts in days; a month is taken as thirty of them.
DAYS = {"Days": 1, "Weeks": 7, "Months": 30, "Years": 365, "Year": 365}
#: The column of the file that speaks of each place.
COLUMN = {"fridge": "Refrigerate", "pantry": "Pantry", "freezer": "Freeze"}

Product = dict[str, Any]


@pytest.fixture(scope="module")
def sheets() -> dict[str, list[list[dict[str, Any]]]]:
    data = json.loads(FOODKEEPER.read_text(encoding="utf-8-sig"))
    return {sheet["name"]: sheet["data"] for sheet in data["sheets"]}


@pytest.fixture(scope="module")
def products(sheets: dict[str, list[list[dict[str, Any]]]]) -> dict[int, Product]:
    rows = ({key: value for cell in row for key, value in cell.items()} for row in sheets["Product"])
    return {int(product["ID"]): product for product in rows}


def longest(product: Product, column: str) -> int | None:
    """The long end of a storage time, in days. The time counted from the day of purchase wins over the plain one."""
    for prefix in (f"DOP_{column}", column):
        top, metric = product.get(f"{prefix}_Max"), product.get(f"{prefix}_Metric")
        if top is not None and metric:
            return round(float(top) * DAYS[str(metric).strip()])
    return None


def test_the_file_is_the_edition_the_catalogue_cites(sheets: dict[str, list[list[dict[str, Any]]]]) -> None:
    current = [{key: value for cell in row for key, value in cell.items()} for row in sheets["Version"]][-1]
    assert (current["Data_Version_Number"], current["Current_Version"], current["Modified_Date"]) == (
        128,
        "Yes",
        "09-06-2018",
    )
    assert len(sheets["Product"]) == 661


def test_a_shelf_life_said_to_come_from_foodkeeper_is_what_the_file_says(products: dict[int, Product]) -> None:
    checked = [food for food in load_catalogue() if food.source == "foodkeeper"]
    assert len(checked) >= 60
    for food in checked:
        assert food.source_row is not None
        product = products[food.source_row]
        assert food.keeps == longest(product, food.source_column or COLUMN[food.place]), food.id
        if food.freezes is not None:
            assert food.freezes == longest(product, "Freeze"), food.id
        for place, days in food.elsewhere.items():  # the other place it may be kept in, from the same product
            assert days == longest(product, COLUMN[place]), (food.id, place)


def test_what_is_still_an_estimate_is_known_and_short() -> None:
    """The foods FoodKeeper does not cover in the form the catalogue has them, each with why.

    A food joins this list on purpose, with its reason, or it does not join the catalogue.
    """
    estimates = sorted(food.id for food in load_catalogue() if food.keeps is not None and food.source is None)
    assert estimates == [
        "avocado",  # the file speaks of ripe ones in the fridge; here they ripen on the counter
        "banana",  # the same
        "chocolate-spread",  # the file lists it and gives no time
        "cooking-cream",  # the file has cream that is kept cold; this one waits in a carton
        "couscous",
        "cured-loin",  # a whole dry-cured loin; the file has dry sausage only once sliced
        "feta",
        "food-colouring",
        "fresh-cheese",
        "fried-onion",
        "green-curry-paste",  # the file has red curry paste, which is another product
        "mozzarella",  # the file has it shredded, not fresh
        "muffins",  # the file's are bakery muffins of a few days; these come wrapped and keep for weeks
        "pumpkin",  # the file speaks of whole ones; here it is bought cut
        "ravioli",  # the file has fresh pasta made at home, of a day or two; these come packed
        "rice-noodles",
        "soy-drink",  # the file gives it once opened, not how long the carton keeps
        "tomato",  # the file gives no time for them out of the freezer
        "tortellini",  # as the ravioli
        "vegetable-stock",  # the file gives it once opened, not how long the carton keeps
    ]
