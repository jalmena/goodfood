"""A dish: reading it, and saying it was cooked."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from goodfood import dishes, events, kitchen
from goodfood.api.deps import Foods, Now, Recipes, Swaps, Zone
from goodfood.beliefs import derive
from goodfood.db.session import DbSession
from goodfood.dishes import Page
from goodfood.recipes import Recipe

router = APIRouter(prefix="/api/v1/dishes", tags=["dishes"])

#: Nobody cooks for more than this at home; it keeps a slip of the finger from emptying the pantry.
MOST_PORTIONS = 12


class Cooked(BaseModel):
    """The dish was cooked. Without a number, the portions this household cooks at a time."""

    portions: float | None = Field(default=None, gt=0, le=MOST_PORTIONS)
    vegetarian: bool = False


class Made(BaseModel):
    """The group of events to take back if it was said by mistake."""

    group_id: uuid.UUID


def _recipe(recipes: Recipes, dish_id: str) -> Recipe:
    recipe = recipes.get(dish_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail="There is no such dish.")
    return recipe


@router.get("/{dish_id}")
def read(
    dish_id: str,
    db: DbSession,
    foods: Foods,
    recipes: Recipes,
    stand_ins: Swaps,
    now: Now,
    zone: Zone,
    vegetarian: bool = False,
    portions: Annotated[float | None, Query(gt=0, le=MOST_PORTIONS)] = None,
) -> Page:
    """The dish as the cook reads it, with what is at home marked.

    It is for the portions asked for. When none are, it is for what this household cooks at a time, which is
    seldom what the recipe happens to be written for.
    """
    recipe = _recipe(recipes, dish_id)
    portions = portions or kitchen.portions(db)
    log = events.live(db)
    cooked_here = any(event.kind == "cooked" and event.recipe_id == dish_id for event in log)
    beliefs = derive(log, foods, now, zone)
    return dishes.page(
        recipe, foods, beliefs, vegetarian=vegetarian, portions=portions, cooked_here=cooked_here, stand_ins=stand_ins
    )


@router.post("/{dish_id}/cooked")
def cooked(
    dish_id: str, said: Cooked, db: DbSession, foods: Foods, recipes: Recipes, stand_ins: Swaps, now: Now, zone: Zone
) -> Made:
    """It was cooked: the pantry gives up what the dish took."""
    recipe = _recipe(recipes, dish_id)
    beliefs = derive(events.live(db), foods, now, zone)
    served = said.portions or kitchen.portions(db)
    group = dishes.cook(
        db, recipe, foods, beliefs, now, vegetarian=said.vegetarian, portions=served, stand_ins=stand_ins
    )
    return Made(group_id=group)
