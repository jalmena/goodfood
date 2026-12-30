"""What can stand in for what: the food a kitchen has instead of the one a recipe asks for.

A recipe asks for crushed tomato and the cupboard holds fried tomato. Most of the time the dish can still be
cooked, with a small change the cook should be told about. Which food stands in for which is written down
ahead of time, in library/stand-ins.toml, with how much of it replaces the other and what to do differently.
It is never worked out at the moment of asking.

The recipe has the last word. A stand-in that leaves the dish what it is (one pasta shape for another) is
taken for any ingredient. One that changes it a little (fried tomato for crushed) is taken for what goes
with the dish and for its seasoning, and for a main ingredient only when the recipe says it accepts it. An
ingredient the recipe marks as exact takes none.
"""

import tomllib
from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from goodfood.catalogue import Catalogue, Food
from goodfood.recipes import Ingredient, Recipe

#: How far the dish stays what it is with the stand-in: the same dish, or close to it.
Grade = Literal["same", "close"]

#: From this share of what a dish wants, an ingredient counts as covered.
COVERED = 0.999


class StandIn(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    #: The food a recipe asks for, and the food that can take its place.
    wanted: str = Field(alias="for")
    use: str
    grade: Grade
    #: Grams (or millilitres) of the stand-in for each gram of what it replaces.
    ratio: float = Field(gt=0)
    #: What the cook does differently, in a sentence or two.
    says: str = Field(min_length=1)


class _Alike(BaseModel):
    """Foods that stand in for one another, gram for gram, without the dish changing."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    foods: tuple[str, ...] = Field(min_length=2)
    #: Foods that may stand in for those and are never asked for themselves.
    also: tuple[str, ...] = ()
    says: str = Field(min_length=1)


class StandIns:
    """Every stand-in goodfood knows, by the food it stands in for."""

    def __init__(self, entries: Iterable[StandIn] = ()) -> None:
        self._for: dict[str, list[StandIn]] = {}
        for entry in entries:
            known = self._for.setdefault(entry.wanted, [])
            if any(other.use == entry.use for other in known):
                raise ValueError(f"{entry.use!r} is listed twice as a stand-in for {entry.wanted!r}")
            known.append(entry)

    def of(self, food_id: str) -> list[StandIn]:
        """What can stand in for a food, in the order it was written down."""
        return self._for.get(food_id, [])

    def __iter__(self) -> Iterator[StandIn]:
        return (entry for entries in self._for.values() for entry in entries)

    def __len__(self) -> int:
        return sum(len(entries) for entries in self._for.values())


def load_stand_ins(catalogue: Catalogue, path: Path | None = None) -> StandIns:
    """Read the stand-ins that ship with goodfood, or the file given. Refuses a file with a mistake in it."""
    if path is None:
        text = resources.files("goodfood").joinpath("library", "stand-ins.toml").read_text(encoding="utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    written = tomllib.loads(text)
    try:
        entries = [StandIn.model_validate(fields) for fields in written.get("stand-in", [])]
        for group in (_Alike.model_validate(fields) for fields in written.get("alike", [])):
            for wanted in group.foods:
                others = [food for food in (*group.foods, *group.also) if food != wanted]
                for use in others:
                    made = {"for": wanted, "use": use, "grade": "same", "ratio": 1.0, "says": group.says}
                    entries.append(StandIn.model_validate(made))
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'stand-in'}: {e['msg']}" for e in error.errors())
        raise ValueError(f"the stand-ins are not right: {problems}") from error
    for entry in entries:
        _check(entry, catalogue)
    return StandIns(entries)


def _check(entry: StandIn, catalogue: Catalogue) -> None:
    wanted, use = catalogue.get(entry.wanted), catalogue.get(entry.use)
    if wanted is None or use is None:
        missing = entry.wanted if wanted is None else entry.use
        raise ValueError(f"the stand-ins are not right: {missing!r} is not in the catalogue")
    if wanted.id == use.id:
        raise ValueError(f"the stand-ins are not right: {wanted.id!r} cannot stand in for itself")
    if wanted.retired:
        raise ValueError(f"the stand-ins are not right: no recipe asks for {wanted.id!r} any more")
    # Nobody who could eat the dish as written should find that they cannot eat it with the stand-in.
    if wanted.suits("vegetarian") and not use.suits("vegetarian"):
        raise ValueError(f"the stand-ins are not right: {use.id!r} would put meat or fish where {wanted.id!r} had none")


def check_recipes(recipes: Iterable[Recipe], stand_ins: StandIns) -> None:
    """Refuse a recipe that accepts, or gives advice about, a stand-in nobody wrote down for that ingredient."""
    for recipe in recipes:
        for version in recipe.versions():
            for ingredient in version.ingredients:
                known = {one.use for one in stand_ins.of(ingredient.food)}
                unknown = sorted((set(ingredient.accepts) | set(ingredient.advice)) - known)
                if unknown:
                    raise ValueError(
                        f"the recipe {recipe.id!r} is not right: "
                        f"{unknown[0]!r} is not written down as a stand-in for {ingredient.food!r}"
                    )


def allowed(ingredient: Ingredient, stand_ins: StandIns) -> list[StandIn]:
    """The stand-ins one ingredient of a recipe takes: what the recipe accepts by name first, then the rest."""
    if ingredient.exact:
        return []
    takes = [
        one
        for one in stand_ins.of(ingredient.food)
        if one.grade == "same" or ingredient.role != "main" or one.use in ingredient.accepts
    ]
    return sorted(takes, key=lambda one: (one.use not in ingredient.accepts, one.grade != "same"))


def grams(food: Food, amount: float) -> float:
    """An amount of a food by weight, so that foods counted differently compare. A millilitre counts as a gram."""
    return amount * food.piece if food.unit == "piece" and food.piece else amount


def in_its_own(food: Food, weight: float) -> float:
    """A weight of a food, in the unit the food is counted in."""
    return weight / food.piece if food.unit == "piece" and food.piece else weight


@dataclass(frozen=True)
class Taken:
    """A stand-in a dish would use: which one, the food it is, and how much of that food in its own unit.

    The amount is empty when what it replaces is not measured: a pinch stands in for a pinch.
    """

    stand_in: StandIn
    food: Food
    amount: float | None


@dataclass(frozen=True)
class Cover:
    """How far what is at home goes towards one ingredient of a dish, from 0 to 1."""

    #: With the food itself, and counting what can stand in for it.
    own: float
    share: float
    taken: tuple[Taken, ...] = ()

    @property
    def whole(self) -> bool:
        return self.share >= COVERED


def _share(there: float, wanted: float | None) -> float:
    """The share of what is wanted that is there. Of what nobody measures, any is all of it."""
    if wanted is None:
        return 1.0 if there > 0 else 0.0
    return min(1.0, there / wanted) if wanted > 0 else 1.0


def cover(
    ingredient: Ingredient,
    food: Food,
    wanted: float | None,
    catalogue: Catalogue,
    at_home: Mapping[str, float],
    stand_ins: StandIns | None,
    spoken_for: Mapping[str, float] | None = None,
    avoid: Collection[str] = (),
) -> Cover:
    """How much of what a dish wants of one ingredient the home covers, with the food itself and with stand-ins.

    `wanted` is in the food's own unit, and empty when the dish does not measure it: then having any is having
    enough. `at_home` is how much there is of each food. `spoken_for` is what the same dish takes of each food
    as an ingredient in its own right, which is not there to stand in for anything else. `avoid` is what those
    who will eat the dish cannot or will not eat: none of it stands in for anything.
    """
    own = _share(at_home.get(food.id, 0.0), wanted)
    if own >= COVERED or stand_ins is None:
        return Cover(own=own, share=own)

    spoken_for = spoken_for or {}
    taken: list[Taken] = []
    left = 1.0 - own  # the share still to cover
    weight = grams(food, wanted) if wanted is not None else 0.0
    for one in allowed(ingredient, stand_ins):
        use = catalogue.get(one.use)
        spare = at_home.get(one.use, 0.0) - spoken_for.get(one.use, 0.0) if use is not None else 0.0
        if use is None or spare <= 0 or one.use in avoid:
            continue
        if wanted is None or weight <= 0:
            return Cover(own=own, share=1.0, taken=(Taken(one, use, None),))
        reach = min(left, grams(use, spare) / one.ratio / weight)  # the share this stand-in can cover
        taken.append(Taken(one, use, in_its_own(use, reach * weight * one.ratio)))
        left -= reach
        if left <= 1 - COVERED:
            break
    return Cover(own=own, share=min(1.0, 1.0 - left), taken=tuple(taken))
