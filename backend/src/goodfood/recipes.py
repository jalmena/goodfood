"""The recipes: the library that ships with goodfood.

Each recipe is one file (library/recipes/<id>.toml), written ahead of time and checked when the server starts:
against the catalogue, so every ingredient is a food goodfood knows in a unit it can count, and against what
the kind of oven it is written for can do. A recipe is never made up at the moment of asking.

Every recipe that is not vegetarian carries its vegetarian version: the ingredients that change and, when the
method changes too, its own steps.
"""

import tomllib
from collections.abc import Iterator
from importlib import resources
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from goodfood.catalogue import Catalogue, Diet, Food, Unit

#: The cuisines that carry weight: Spanish and Mediterranean, East and South-East Asian, Indian and Middle
#: Eastern, Latin American.
Family = Literal["spanish", "asian", "indian", "latin"]
Meal = Literal["main", "breakfast", "snack"]
#: What a kitchen may have. A combination microwave gives forced air, the crisp plate, the grill and steam.
Equipment = Literal["hob", "blender", "microwave", "forced-air", "crisp", "grill", "steamer"]
#: What an ingredient is to its dish. A dish is "at home" by its main and side ingredients, not its seasoning.
Role = Literal["main", "side", "seasoning"]
Mode = Literal["forced-air", "crisp", "grill", "microwave", "steam"]

#: The equipment each way of using the oven needs.
MODE_NEEDS: dict[str, str] = {
    "forced-air": "forced-air",
    "crisp": "crisp",
    "grill": "grill",
    "microwave": "microwave",
    "steam": "steamer",
}
#: Forced air in a combination microwave goes from 40 to 200 degrees in steps of 5, always preheated.
FORCED_AIR = range(40, 201, 5)
#: No programme runs for longer than this many minutes.
LONGEST_PROGRAM = 90
#: A dish for a working day asks for no more than this many minutes of work.
WEEKDAY_WORK = 15


class _Part(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Shown(_Part):
    """How an ingredient reads when it is not read by its weight: 2 "dientes de ajo"."""

    amount: float = Field(gt=0)
    one: str
    many: str


class Ingredient(_Part):
    food: str
    #: How much, for the portions the recipe is written for. Empty for a pinch of something nobody counts.
    amount: float | None = Field(default=None, gt=0)
    unit: Unit | None = None
    role: Role = "side"
    optional: bool = False
    #: How it reads when its weight is not how a cook thinks of it.
    shown: Shown | None = None
    #: How it reads when it is not measured at all: "sal".
    text: str | None = None
    #: What to do to it before starting: "en lomos", "picado fino".
    cut: str | None = None
    #: Nothing stands in for it: without it this is another dish (see goodfood.standins).
    exact: bool = False
    #: Stand-ins the recipe takes for it by name, though they change the dish a little. A main ingredient takes
    #: no such stand-in unless it is named here.
    accepts: tuple[str, ...] = ()
    #: What this dish in particular does differently with a stand-in, when the general advice does not fit.
    advice: dict[str, str] = {}

    @model_validator(mode="after")
    def _measured_or_not(self) -> Self:
        if (self.amount is None) != (self.unit is None):
            raise ValueError("an amount comes with its unit")
        if self.amount is None and self.text is None:
            raise ValueError("an ingredient that is not measured says how it reads")
        if self.text is not None and self.shown is not None:
            raise ValueError("an ingredient reads one way: by `shown` or by `text`")
        if self.exact and (self.accepts or self.advice):
            raise ValueError("an ingredient that is exact takes no stand-in")
        if len(set(self.accepts)) != len(self.accepts) or self.food in self.accepts:
            raise ValueError("a stand-in is named once, and it is another food")
        return self


class Program(_Part):
    """One use of the oven."""

    mode: Mode
    minutes: int = Field(gt=0, le=LONGEST_PROGRAM)
    temperature: int | None = None
    #: Microwave power, in watts.
    power: int | None = Field(default=None, ge=90, le=1000)
    preheat: bool = False

    @model_validator(mode="after")
    def _possible(self) -> Self:
        if self.mode == "forced-air":
            if self.temperature not in FORCED_AIR:
                raise ValueError("forced air goes from 40 to 200 degrees, in steps of 5")
            if not self.preheat:
                raise ValueError("forced air is always preheated")
        elif self.temperature is not None:
            raise ValueError("only forced air has a temperature")
        if (self.mode == "microwave") != (self.power is not None):
            raise ValueError("a microwave programme says its power, and only a microwave programme does")
        return self


class Step(_Part):
    text: str = Field(min_length=1)
    program: Program | None = None


class Swap(_Part):
    """In the vegetarian version, one ingredient leaves and others come in its place."""

    out: str
    into: tuple[Ingredient, ...] = ()


class Vegetarian(_Part):
    name: str = Field(min_length=1)
    swaps: tuple[Swap, ...] = Field(min_length=1)
    #: Its own steps, when the method changes and not only the ingredients.
    steps: tuple[Step, ...] = ()
    hands_on: int | None = Field(default=None, gt=0)
    total: int | None = Field(default=None, gt=0)


class Version(BaseModel):
    """A recipe as it is cooked: the way it is written, or its vegetarian version."""

    model_config = ConfigDict(frozen=True)

    name: str
    vegetarian: bool
    hands_on: int
    total: int
    ingredients: tuple[Ingredient, ...]
    steps: tuple[Step, ...]


class Recipe(_Part):
    id: str = Field(pattern=r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
    name: str = Field(min_length=1)
    #: Its cuisine. A dish always has one; a breakfast or a snack need not.
    family: Family | None = None
    meal: Meal = "main"
    #: The portions it is written for.
    serves: int = Field(gt=0)
    #: Minutes of work, and minutes from starting to the table.
    hands_on: int = Field(gt=0)
    total: int = Field(gt=0)
    #: A longer dish, for a weekend with time.
    weekend: bool = False
    needs: tuple[Equipment, ...] = ()
    ingredients: tuple[Ingredient, ...] = Field(min_length=1)
    steps: tuple[Step, ...] = Field(min_length=1)
    vegetarian: Vegetarian | None = None
    #: The technique it teaches, when it teaches one, explained in a few lines.
    technique: str | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.meal == "main" and self.family is None:
            raise ValueError("a dish says which family of cuisine it belongs to")
        if self.hands_on > self.total:
            raise ValueError("the work cannot take longer than the whole dish")
        if not self.weekend and self.hands_on > WEEKDAY_WORK:
            raise ValueError(f"a dish that is not for the weekend asks for {WEEKDAY_WORK} minutes of work at most")
        foods = [ingredient.food for ingredient in self.ingredients]
        if len(set(foods)) != len(foods):
            raise ValueError("an ingredient is listed once")
        if not any(ingredient.role == "main" for ingredient in self.ingredients):
            raise ValueError("a dish has at least one main ingredient")
        if self.vegetarian is not None:
            for swap in self.vegetarian.swaps:
                if swap.out not in foods:
                    raise ValueError(f"the vegetarian version takes out {swap.out!r}, which the dish does not have")
        for version in self.versions():
            used = {MODE_NEEDS[step.program.mode] for step in version.steps if step.program is not None}
            missing = sorted(used - set(self.needs))
            if missing:
                raise ValueError(f"its steps use {', '.join(missing)}, which it does not say it needs")
        return self

    def version(self, vegetarian: bool = False) -> Version:
        """The recipe as written, or its vegetarian version. A dish that is vegetarian as written has only one."""
        veg = self.vegetarian
        if not vegetarian or veg is None:
            return Version(
                name=self.name,
                vegetarian=False,
                hands_on=self.hands_on,
                total=self.total,
                ingredients=self.ingredients,
                steps=self.steps,
            )
        swaps = {swap.out: swap.into for swap in veg.swaps}
        ingredients: list[Ingredient] = []
        for ingredient in self.ingredients:
            ingredients.extend(swaps.get(ingredient.food, (ingredient,)))
        return Version(
            name=veg.name,
            vegetarian=True,
            hands_on=veg.hands_on or self.hands_on,
            total=veg.total or self.total,
            ingredients=tuple(ingredients),
            steps=veg.steps or self.steps,
        )

    def versions(self) -> list[Version]:
        return [self.version()] + ([self.version(vegetarian=True)] if self.vegetarian else [])


def in_its_unit(ingredient: Ingredient, food: Food) -> float | None:
    """An ingredient's amount in the unit its food is counted in. Empty for what is not measured.

    Grams of a food counted by the piece become pieces, by what a piece weighs. Nothing else converts.
    """
    if ingredient.amount is None:
        return None
    if ingredient.unit == food.unit:
        return ingredient.amount
    if ingredient.unit == "g" and food.piece is not None:
        return ingredient.amount / food.piece
    raise ValueError(f"{food.id!r} is counted in {food.unit}, and the recipe gives it in {ingredient.unit}")


def needed(version: Version, portions: float, serves: int, catalogue: Catalogue) -> dict[str, float]:
    """What cooking that many portions takes from the pantry, in each food's own unit. Staples are not counted."""
    takes: dict[str, float] = {}
    for ingredient in version.ingredients:
        food = catalogue[ingredient.food]
        amount = in_its_unit(ingredient, food)
        if amount is not None and not food.staple:
            takes[food.id] = takes.get(food.id, 0) + amount * portions / serves
    return takes


def diet_of(version: Version, catalogue: Catalogue) -> Diet:
    """The strictest way of eating that can still eat it."""
    diets: tuple[Diet, ...] = ("vegan", "vegetarian", "pescatarian", "omnivore")
    return max((catalogue[ingredient.food].diet for ingredient in version.ingredients), key=diets.index)


class Library:
    def __init__(self, recipes: list[Recipe]) -> None:
        self._recipes = {recipe.id: recipe for recipe in recipes}
        names = [version.name for recipe in recipes for version in recipe.versions()]
        repeated = sorted({name for name in names if names.count(name) > 1})
        if repeated:
            raise ValueError(f"two dishes share a name: {', '.join(repeated)}")

    def __getitem__(self, recipe_id: str) -> Recipe:
        return self._recipes[recipe_id]

    def __contains__(self, recipe_id: object) -> bool:
        return recipe_id in self._recipes

    def __iter__(self) -> Iterator[Recipe]:
        return iter(self._recipes.values())

    def __len__(self) -> int:
        return len(self._recipes)

    def get(self, recipe_id: str) -> Recipe | None:
        return self._recipes.get(recipe_id)


def read_recipe(recipe_id: str, text: str, catalogue: Catalogue) -> Recipe:
    """Read one recipe and check it against the catalogue. Refuses a recipe with a mistake in it, and says which."""
    try:
        recipe = Recipe.model_validate({"id": recipe_id, **tomllib.loads(text)})
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'recipe'}: {e['msg']}" for e in error.errors())
        raise ValueError(f"the recipe {recipe_id!r} is not right: {problems}") from error
    try:
        _check_against(recipe, catalogue)
    except ValueError as error:
        raise ValueError(f"the recipe {recipe_id!r} is not right: {error}") from error
    return recipe


def _check_against(recipe: Recipe, catalogue: Catalogue) -> None:
    for version in recipe.versions():
        for ingredient in version.ingredients:
            food = catalogue.get(ingredient.food)
            if food is None:
                raise ValueError(f"{ingredient.food!r} is not in the catalogue")
            in_its_unit(ingredient, food)
            if ingredient.amount is None and not (food.staple or ingredient.role == "seasoning"):
                raise ValueError(f"{food.id!r} needs an amount: only staples and seasoning go unmeasured")
        foods = [ingredient.food for ingredient in version.ingredients]
        if len(set(foods)) != len(foods):
            raise ValueError("the vegetarian version lists an ingredient twice")
    as_written = diet_of(recipe.version(), catalogue)
    if as_written in ("vegan", "vegetarian"):
        if recipe.vegetarian is not None:
            raise ValueError("it is vegetarian as written, so it needs no vegetarian version")
    elif recipe.vegetarian is None:
        raise ValueError("it has meat or fish, so it needs its vegetarian version")
    elif diet_of(recipe.version(vegetarian=True), catalogue) not in ("vegan", "vegetarian"):
        raise ValueError("its vegetarian version still has meat or fish")


def load_library(catalogue: Catalogue, folder: Path | None = None) -> Library:
    """Read the recipes that ship with goodfood, or those in the folder given."""
    if folder is None:
        shipped = resources.files("goodfood").joinpath("library", "recipes")
        files = sorted((entry.name, entry.read_text(encoding="utf-8")) for entry in shipped.iterdir())
    else:
        files = sorted((path.name, path.read_text(encoding="utf-8")) for path in folder.iterdir())
    recipes = [
        read_recipe(name.removesuffix(".toml"), text, catalogue) for name, text in files if name.endswith(".toml")
    ]
    return Library(recipes)
