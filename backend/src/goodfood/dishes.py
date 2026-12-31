"""A dish as the cook reads it: what goes in, already worded and scaled to the portions, and what to do.

Cooking it is one event in the log, with one more for each food it used, so the pantry follows and the whole
thing can be taken back at once.
"""

import uuid
from collections.abc import Collection, Mapping
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from goodfood import events, words
from goodfood.beliefs import Belief
from goodfood.catalogue import Catalogue
from goodfood.recipes import Recipe, in_its_unit, needed
from goodfood.standins import COVERED, StandIns, cover

#: Whether an ingredient is at home: all of it, part of it, none, something that can stand in for it, or nobody
#: keeps count (salt, a pinch of cumin).
Have = Literal["all", "some", "none", "instead", "uncounted"]


class Line(BaseModel):
    """One ingredient, as it reads."""

    food_id: str
    text: str
    have: Have
    optional: bool = False
    #: Not every maker makes it alike: the label has the last word on who can eat it.
    check_label: bool = False
    #: What to use in its place and what to do differently, when it is missing and something at home stands in.
    instead: str | None = None


class Stage(BaseModel):
    """One step, and the use of the oven it asks for, in words."""

    text: str
    oven: str | None = None


class Page(BaseModel):
    id: str
    name: str
    #: Whether this is a dish without meat or fish, and what its other version is called, when it has one.
    vegetarian: bool
    other: str | None = None
    #: The meals it is scaled to: one for each of those who eat, each at their own size.
    portions: float
    #: What that comes to when somebody does not eat a plain portion: "Cuento para ti ración y media".
    sized: str | None = None
    hands_on_min: int
    total_min: int
    needs: list[str]
    ingredients: list[Line]
    steps: list[Stage]
    technique: str | None = None
    #: Whether it has ever been cooked in this kitchen. Until then it is a recipe on paper.
    cooked_here: bool
    #: What the owner said the last time they cooked it, for this time: "La última vez le faltó horno."
    last_time: str | None = None


def page(
    recipe: Recipe,
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    *,
    vegetarian: bool = False,
    portions: float | None = None,
    cooked_here: bool = False,
    stand_ins: StandIns | None = None,
    avoid: Collection[str] = (),
    meals: float | None = None,
    sized: str | None = None,
    last_time: str | None = None,
) -> Page:
    """The dish for that many portions (the ones it is written for, unless told), in the version asked for.

    An ingredient that is missing while something at home can stand in for it says what to use and how;
    nothing that those who eat the dish avoid is proposed. `portions` is in the portions the recipe is
    written for. `meals` is what the page calls them, when the diners do not all eat a plain portion, and
    `sized` says so in words.
    """
    version = recipe.version(vegetarian)
    portions = portions or recipe.serves
    scale = portions / recipe.serves
    amounts = {food_id: belief.amount for food_id, belief in beliefs.items()}
    spoken_for = needed(version, portions, recipe.serves, catalogue)
    lines = []
    for ingredient in version.ingredients:
        food = catalogue[ingredient.food]
        wanted = in_its_unit(ingredient, food)
        have: Have = "uncounted"
        instead = None
        if not food.staple:
            scaled = wanted * scale if wanted is not None else None
            found = cover(ingredient, food, scaled, catalogue, amounts, stand_ins, spoken_for, avoid)
            if found.own >= COVERED:
                have = "all"
            elif found.whole and found.taken:
                have, taken = "instead", found.taken[0]
                advice = ingredient.advice.get(taken.stand_in.use) or taken.stand_in.says
                instead = words.use_instead(taken.food, taken.amount, advice, some_is_there=found.own > 0)
            else:
                have = "some" if amounts.get(food.id, 0) > 0 else "none"
        lines.append(
            Line(
                food_id=food.id,
                text=words.ingredient(ingredient, food, scale),
                have=have,
                optional=ingredient.optional,
                check_label=food.varies,
                instead=instead,
            )
        )
    others = [other for other in recipe.versions() if other.vegetarian != version.vegetarian]
    return Page(
        id=recipe.id,
        name=version.name,
        vegetarian=all(catalogue[ingredient.food].suits("vegetarian") for ingredient in version.ingredients),
        other=others[0].name if others else None,
        portions=meals if meals is not None else portions,
        sized=sized,
        hands_on_min=version.hands_on,
        total_min=version.total,
        needs=[words.EQUIPMENT[name] for name in recipe.needs],
        ingredients=lines,
        steps=[
            Stage(text=step.text, oven=words.oven(step.program) if step.program else None) for step in version.steps
        ],
        technique=recipe.technique,
        cooked_here=cooked_here,
        last_time=last_time,
    )


def cook(
    db: Session,
    recipe: Recipe,
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    now: datetime,
    *,
    vegetarian: bool = False,
    portions: float | None = None,
    stand_ins: StandIns | None = None,
    avoid: Collection[str] = (),
    table: Mapping[str, Any] | None = None,
) -> uuid.UUID:
    """Record that the dish was cooked, and what it took from the pantry. One group, taken back as one.

    `portions` is in the portions the recipe is written for. `table` is who it was cooked for, kept with the
    dish so that the week can tell what the owner ate from what a guest did.

    An optional ingredient counts as used only if it was at home: goodfood cannot know, and guesses yes. The
    same guess is made about a stand-in: where the food a dish asks for was short and something at home could
    take its place, that is what is taken as used.
    """
    version = recipe.version(vegetarian)
    portions = portions or recipe.serves
    dish = events.record(
        db,
        "cooked",
        "cooking",
        at=now,
        recipe_id=recipe.id,
        portions=portions,
        detail={"vegetarian": version.vegetarian, "name": version.name, **(table or {})},
    )
    amounts = {food_id: belief.amount for food_id, belief in beliefs.items()}
    spoken_for = needed(version, portions, recipe.serves, catalogue)

    def used(food_id: str, amount: float, instead_of: str | None = None) -> None:
        if amount > 0:
            events.record(
                db,
                "used",
                "cooking",
                at=now,
                group_id=dish.group_id,
                food_id=food_id,
                amount=amount,
                recipe_id=recipe.id,
                detail={"instead_of": instead_of} if instead_of else None,
            )

    for ingredient in version.ingredients:
        food = catalogue[ingredient.food]
        wanted = spoken_for.get(food.id) if ingredient.amount is not None else None
        if wanted is None or (ingredient.optional and amounts.get(food.id, 0) <= 0):
            continue
        found = cover(ingredient, food, wanted, catalogue, amounts, stand_ins, spoken_for, avoid)
        if not found.taken:
            used(food.id, wanted)
            continue
        used(food.id, wanted * found.own)
        for taken in found.taken:
            used(taken.food.id, taken.amount or 0, instead_of=food.id)
    return dish.group_id
