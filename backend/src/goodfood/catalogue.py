"""The catalogue: the foods goodfood knows, where each is kept, how long it keeps and who can eat it.

It ships with the application as one file (library/foods.toml) and is read when the server starts. A food is
a kind of ingredient, "chicken breast" or "jarred chickpeas", never a brand or a product.
"""

import re
import tomllib
import unicodedata
from collections.abc import Iterator, Mapping
from importlib import resources
from pathlib import Path
from typing import Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from goodfood.events import Place

Group = Literal[
    "vegetable",
    "fruit",
    "herb",
    "meat",
    "fish",
    "egg",
    "dairy",
    "legume",
    "grain",
    "bread",
    "nut",
    "oil",
    "condiment",
    "spice",
    "sweet",
    "drink",
    "prepared",
]
Unit = Literal["g", "ml", "piece"]
#: Ways of eating, from the strictest. A food names the strictest one that still allows it.
Diet = Literal["vegan", "vegetarian", "pescatarian", "omnivore"]
#: The fourteen allergens European law requires to be declared (Regulation 1169/2011, annex II).
Allergen = Literal[
    "gluten",
    "crustaceans",
    "eggs",
    "fish",
    "peanuts",
    "soy",
    "milk",
    "nuts",
    "celery",
    "mustard",
    "sesame",
    "sulphites",
    "lupin",
    "molluscs",
]
#: Where a shelf life was checked: the FDA's storage chart or the USDA's FoodKeeper data. Each is cited at
#: the top of library/foods.toml.
Source = Literal["fda", "foodkeeper"]

DIETS: tuple[str, ...] = get_args(Diet)


class Food(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
    #: In Spanish, as it reads in a sentence: "alcachofas", "pollo".
    name: str = Field(min_length=1)
    #: Its article, which also says its gender and whether it is spoken of in the plural.
    article: Literal["el", "la", "los", "las"]
    group: Group
    #: Where it is normally kept.
    place: Place
    #: Days it stays good there, counted from the day it came in. Empty: it does not spoil in any time that matters.
    keeps: int | None = Field(default=None, gt=0)
    #: Days it stays good in the freezer, when it freezes well.
    freezes: int | None = Field(default=None, gt=0)
    #: Days it stays good in the fridge or the cupboards when it is kept in the one that is not its usual place.
    #: Only what the source says: where it is silent, the usual shelf life is taken.
    elsewhere: dict[Place, int] = {}
    unit: Unit
    #: Grams in one piece, for food that is bought and used by the piece.
    piece: float | None = Field(default=None, gt=0)
    #: What one piece is called, and several: "huevo" and "huevos", "cabeza de ajo" and "cabezas de ajo".
    one: str | None = None
    many: str | None = None
    #: How much usually comes home at once, in its unit.
    pack: float = Field(gt=0)
    #: Months of its season where the first household lives. Empty: it has none that matters.
    season: tuple[int, ...] = ()
    contains: tuple[Allergen, ...] = ()
    diet: Diet = "vegan"
    #: A basic the kitchen is assumed to have, like salt. It is never asked about.
    staple: bool = False
    #: Whether a dish can be built around it as its protein.
    protein: bool = False
    #: Not every maker makes it alike (some curry pastes carry shrimp, some stocks celery): the label has the
    #: last word on who can eat it.
    varies: bool = False
    #: Where `keeps` and `freezes` were checked. Empty: an estimate on the cautious side, still to be checked.
    source: Source | None = None
    #: A food the catalogue no longer offers (it was split into finer ones) and still recognises, so what a
    #: kitchen already holds of it does not vanish.
    retired: bool = False
    #: Where the catalogue keeps it, when this household keeps it somewhere else (see Catalogue.kept).
    usual: Place | None = None
    #: Grams of protein in 100 g (or 100 ml) of the part of it that is eaten, and the food of the ANSES-CIQUAL
    #: table it was read from, by its code. Empty: nobody has looked it up, and it counts for nothing.
    protein_g: float | None = Field(default=None, ge=0, le=100)
    ciqual: int | None = Field(default=None, gt=0)
    #: The share of what is weighed that is eaten: an egg without its shell. The table speaks of that part only.
    edible: float = Field(default=1.0, gt=0, le=1)
    #: What kind of meat it is, for a food that is one: the week counts red and processed meat apart.
    meat: Literal["poultry", "red", "processed"] | None = None
    #: The product of FoodKeeper that vouches for them, by its ID in that file, and the column `keeps` was read
    #: from when it is not the one for the place the food is kept in (cheese, once it is opened).
    source_row: int | None = Field(default=None, gt=0)
    source_column: str | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        by_piece = self.unit == "piece"
        if by_piece != (self.piece is not None) or by_piece != (self.one is not None) or by_piece != bool(self.many):
            raise ValueError(
                "a food counted by the piece, and only such a food, says what a piece weighs and is called"
            )
        if len(set(self.season)) != len(self.season) or any(not 1 <= month <= 12 for month in self.season):
            raise ValueError("a season is a list of different months, from 1 to 12")
        if len(set(self.contains)) != len(self.contains):
            raise ValueError("an allergen is listed once")
        # A food a household moved to a place nobody gave it a shelf life for keeps, elsewhere, the one its
        # source gave it where it is usually kept: spinach in the freezer still has its five days in the fridge.
        if self.source is not None and self.keeps is None and self.freezes is None and not self.elsewhere:
            raise ValueError("a source is for a shelf life, and this food has none")
        if (self.source == "foodkeeper") != (self.source_row is not None):
            raise ValueError(
                "a shelf life checked against FoodKeeper, and only such a one, names the product it was read from"
            )
        if self.source_column is not None and self.source_row is None:
            raise ValueError("a column is named only together with the product it belongs to")
        if (self.protein_g is None) != (self.ciqual is None):
            raise ValueError("a food's protein comes with the food of the table it was read from, and only so")
        if self.meat is not None and self.group != "meat":
            raise ValueError("only meat is a kind of meat")
        # As the catalogue ships, a shelf life elsewhere is one the source gives. A food a household has moved
        # (it has a `usual` place) carries there the one it had where it used to be.
        misplaced = self.place in self.elsewhere or "freezer" in self.elsewhere
        if self.elsewhere and self.usual is None and (self.source != "foodkeeper" or misplaced):
            raise ValueError(
                "a shelf life elsewhere comes from FoodKeeper and is for the fridge or the cupboards, not its own place"
            )
        if any(days <= 0 for days in self.elsewhere.values()):
            raise ValueError("a shelf life is a positive number of days")
        return self

    @property
    def plural(self) -> bool:
        return self.article in ("los", "las")

    def suits(self, diet: Diet) -> bool:
        """Whether somebody who eats that way can eat this."""
        return DIETS.index(self.diet) <= DIETS.index(diet)

    def in_season(self, month: int) -> bool:
        return month in self.season

    def window(self, place: Place) -> int | None:
        """Days it stays good in that place: its own, the freezer, or the other of the fridge and the cupboards."""
        if place == self.place:
            return self.keeps
        if place == "freezer":
            return self.freezes
        return self.elsewhere.get(place, self.keeps)


class Catalogue:
    def __init__(self, foods: list[Food]) -> None:
        self._foods = {food.id: food for food in foods}
        names = [fold(food.name) for food in foods]
        repeated = sorted({name for name in names if names.count(name) > 1})
        if repeated:
            raise ValueError(f"two foods share a name: {', '.join(repeated)}")

    def __getitem__(self, food_id: str) -> Food:
        return self._foods[food_id]

    def __contains__(self, food_id: object) -> bool:
        return food_id in self._foods

    def __iter__(self) -> Iterator[Food]:
        return iter(self._foods.values())

    def __len__(self) -> int:
        return len(self._foods)

    def get(self, food_id: str) -> Food | None:
        return self._foods.get(food_id)

    def offered(self) -> list[Food]:
        """The foods a kitchen is asked about: all but the retired ones."""
        return [food for food in self if not food.retired]

    def kept(self, where: Mapping[str, Place]) -> "Catalogue":
        """The catalogue as one household keeps it: each food it keeps somewhere else, moved there.

        A moved food takes the shelf life of its new place and remembers its usual one.
        """
        foods = []
        for food in self:
            place = where.get(food.id, food.place)
            if place == food.place:
                foods.append(food)
                continue
            elsewhere = {spot: days for spot, days in food.elsewhere.items() if spot != place}
            if food.place != "freezer" and food.keeps is not None:
                elsewhere[food.place] = food.keeps
            update = {"place": place, "keeps": food.window(place), "elsewhere": elsewhere, "usual": food.place}
            if food.place == "freezer":
                update["freezes"] = food.keeps
            foods.append(food.model_copy(update=update))
        return Catalogue(foods)

    def search(self, text: str, limit: int = 20) -> list[Food]:
        """Foods whose name has the text, ignoring case and accents. Names that begin with it come first."""
        wanted = fold(text)
        if not wanted:
            return []
        begins = [food for food in self.offered() if _words_begin(fold(food.name), wanted)]
        has = [food for food in self.offered() if wanted in fold(food.name) and food not in begins]
        return (
            sorted(begins, key=lambda food: alphabetical(food.name))[:limit]
            + sorted(has, key=lambda food: alphabetical(food.name))[: max(0, limit - len(begins))]
        )


def fold(text: str) -> str:
    """Lower case, without accents: "Brócoli" and "brocoli" are the same search."""
    decomposed = unicodedata.normalize("NFD", text.strip().lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def alphabetical(text: str) -> str:
    """A key that puts names in order as Spanish does: accents do not count, and ñ is a letter after n.

    The tilde stands in for it because it sorts after every letter, so "piña" follows "pino" and "ñora" follows
    "nueces" and comes before "orégano".
    """
    composed = unicodedata.normalize("NFC", text)
    return fold(composed.replace("ñ", "n~").replace("Ñ", "n~"))


def _words_begin(name: str, wanted: str) -> bool:
    return any(word.startswith(wanted) for word in re.split(r"\s+", name)) or name.startswith(wanted)


def load_catalogue(path: Path | None = None) -> Catalogue:
    """Read the catalogue that ships with goodfood, or the file given. Refuses a file with a mistake in it."""
    if path is None:
        text = resources.files("goodfood").joinpath("library", "foods.toml").read_text(encoding="utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    foods = []
    for food_id, fields in tomllib.loads(text).items():
        try:
            foods.append(Food.model_validate({"id": food_id, **fields}))
        except ValidationError as error:
            problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'food'}: {e['msg']}" for e in error.errors())
            raise ValueError(f"the food {food_id!r} is not right: {problems}") from error
    return Catalogue(foods)
