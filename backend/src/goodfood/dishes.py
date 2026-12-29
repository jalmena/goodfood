"""A dish as the cook reads it: what goes in, already worded and scaled to the portions, and what to do.

Cooking it is one event in the log, with one more for each food it used, so the pantry follows and the whole
thing can be taken back at once.
"""

import uuid
from collections.abc import Mapping
from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from goodfood import events, words
from goodfood.beliefs import Belief
from goodfood.catalogue import Catalogue
from goodfood.recipes import Recipe, in_its_unit, needed

#: Whether an ingredient is at home: all of it, part of it, none, or nobody keeps count (salt, a pinch of cumin).
Have = Literal["all", "some", "none", "uncounted"]

COMPLETE = 0.999


class Line(BaseModel):
    """One ingredient, as it reads."""

    food_id: str
    text: str
    have: Have
    optional: bool = False
    #: Not every maker makes it alike: the label has the last word on who can eat it.
    check_label: bool = False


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
    portions: float
    hands_on_min: int
    total_min: int
    needs: list[str]
    ingredients: list[Line]
    steps: list[Stage]
    technique: str | None = None
    #: Whether it has ever been cooked in this kitchen. Until then it is a recipe on paper.
    cooked_here: bool


def page(
    recipe: Recipe,
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    *,
    vegetarian: bool = False,
    portions: float | None = None,
    cooked_here: bool = False,
) -> Page:
    """The dish for that many portions (the ones it is written for, unless told), in the version asked for."""
    version = recipe.version(vegetarian)
    portions = portions or recipe.serves
    scale = portions / recipe.serves
    lines = []
    for ingredient in version.ingredients:
        food = catalogue[ingredient.food]
        wanted = in_its_unit(ingredient, food)
        have: Have = "uncounted"
        if wanted is not None and not food.staple:
            belief = beliefs.get(food.id)
            there = belief.amount if belief is not None else 0
            have = "all" if there >= wanted * scale * COMPLETE else "some" if there > 0 else "none"
        elif not food.staple:
            belief = beliefs.get(food.id)
            have = "all" if belief is not None and belief.amount > 0 else "none"
        lines.append(
            Line(
                food_id=food.id,
                text=words.ingredient(ingredient, food, scale),
                have=have,
                optional=ingredient.optional,
                check_label=food.varies,
            )
        )
    others = [other for other in recipe.versions() if other.vegetarian != version.vegetarian]
    return Page(
        id=recipe.id,
        name=version.name,
        vegetarian=all(catalogue[ingredient.food].suits("vegetarian") for ingredient in version.ingredients),
        other=others[0].name if others else None,
        portions=portions,
        hands_on_min=version.hands_on,
        total_min=version.total,
        needs=[words.EQUIPMENT[name] for name in recipe.needs],
        ingredients=lines,
        steps=[
            Stage(text=step.text, oven=words.oven(step.program) if step.program else None) for step in version.steps
        ],
        technique=recipe.technique,
        cooked_here=cooked_here,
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
) -> uuid.UUID:
    """Record that the dish was cooked, and what it took from the pantry. One group, taken back as one.

    An optional ingredient counts as used only if it was at home: goodfood cannot know, and guesses yes.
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
        detail={"vegetarian": version.vegetarian, "name": version.name},
    )
    optional = {ingredient.food for ingredient in version.ingredients if ingredient.optional}
    for food_id, amount in needed(version, portions, recipe.serves, catalogue).items():
        belief = beliefs.get(food_id)
        if food_id in optional and (belief is None or belief.amount <= 0):
            continue
        events.record(
            db, "used", "cooking", at=now, group_id=dish.group_id, food_id=food_id, amount=amount, recipe_id=recipe.id
        )
    return dish.group_id
