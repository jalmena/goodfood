"""The shopping list: reading it, ticking it, and saying what goes on it and what does not.

Every change is a thing that is so or is not (bought, refused), so it is put or deleted and can be sent again
without harm: a phone that lost its connection in the shop repeats what it could not say.
"""

import uuid
from typing import Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from goodfood import kitchen, shopping
from goodfood.api.deps import AppSettings, Diners, Foods, Lean, Now, Recipes, Swaps, Zone
from goodfood.catalogue import Food
from goodfood.db.session import DbSession
from goodfood.recipes import Recipe
from goodfood.shopping import ShoppingList

router = APIRouter(prefix="/api/v1/shopping", tags=["shopping"])


class Ticked(BaseModel):
    """How much came home. Without an amount, what usually comes home at once."""

    amount: float | None = Field(default=None, gt=0)


class Wanted(BaseModel):
    """A line of the owner's own: a food of the catalogue, or anything else in words. One of the two."""

    #: The page names the line, so that sending it twice adds it once.
    id: uuid.UUID | None = None
    food_id: str | None = None
    text: str | None = Field(default=None, max_length=80)
    amount: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _one_of_the_two(self) -> Self:
        if (self.food_id is None) == (not (self.text or "").strip()):
            raise ValueError("name a food or write some words, one of the two")
        return self


class Added(BaseModel):
    id: uuid.UUID


def _food(foods: Foods, food_id: str) -> Food:
    food = foods.get(food_id)
    if food is None:
        raise HTTPException(status_code=404, detail="There is no such food in the catalogue.")
    return food


def _dish(recipes: Recipes, dish_id: str) -> Recipe:
    recipe = recipes.get(dish_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail="There is no such dish.")
    return recipe


@router.get("")
def read(
    db: DbSession,
    foods: Foods,
    recipes: Recipes,
    stand_ins: Swaps,
    people: Diners,
    settings: AppSettings,
    leaning: Lean,
    now: Now,
    zone: Zone,
) -> ShoppingList:
    """The list as it stands: what goodfood proposes, what the owner wrote and what was ticked today."""
    return shopping.look(
        db,
        recipes,
        foods,
        now,
        zone,
        diners=people,
        kitchen=kitchen.equipment(db, settings.equipment),
        stand_ins=stand_ins,
        horizon=kitchen.horizon(db),
        leaning=leaning,
    )


@router.put("/foods/{food_id}/bought", status_code=204)
def tick(food_id: str, said: Ticked, db: DbSession, foods: Foods, now: Now, zone: Zone) -> None:
    """Ticked while shopping: the food is at home. Ticking it again the same day changes nothing."""
    shopping.tick(db, _food(foods, food_id), now, zone, amount=said.amount)


@router.delete("/foods/{food_id}/bought", status_code=204)
def untick(food_id: str, db: DbSession, foods: Foods, now: Now, zone: Zone) -> None:
    """The tick was a slip: the purchase stops counting."""
    shopping.untick(db, _food(foods, food_id), now, zone)


@router.put("/foods/{food_id}/refused", status_code=204)
def refuse_food(food_id: str, db: DbSession, foods: Foods, now: Now) -> None:
    """Not this one: goodfood stops proposing the food until it comes home again."""
    shopping.refuse_food(db, _food(foods, food_id), now)


@router.delete("/foods/{food_id}/refused", status_code=204)
def accept_food(food_id: str, db: DbSession, foods: Foods, now: Now) -> None:
    """The refusal was a slip, or a change of mind."""
    shopping.accept_food(db, _food(foods, food_id), now)


@router.put("/dishes/{dish_id}/refused", status_code=204)
def refuse_dish(dish_id: str, db: DbSession, recipes: Recipes, now: Now) -> None:
    """Not this dish now: the list is made for another."""
    shopping.refuse_dish(db, _dish(recipes, dish_id), now)


@router.delete("/dishes/{dish_id}/refused", status_code=204)
def accept_dish(dish_id: str, db: DbSession, recipes: Recipes, now: Now) -> None:
    """The dish may be proposed again."""
    shopping.accept_dish(db, _dish(recipes, dish_id), now)


@router.post("/items")
def add(said: Wanted, db: DbSession, foods: Foods, now: Now) -> Added:
    """Write a line on the list. The same line sent twice is written once."""
    food = _food(foods, said.food_id) if said.food_id is not None else None
    item = shopping.add(db, now, item_id=said.id, food=food, text=said.text, amount=said.amount)
    return Added(id=item.id)


@router.delete("/items/{item_id}", status_code=204)
def remove(item_id: uuid.UUID, db: DbSession, now: Now) -> None:
    """Take one of the owner's own lines off the list. A line that is already gone is gone."""
    try:
        shopping.remove(db, item_id, now)
    except LookupError:
        return


def _tick_item(db: DbSession, item_id: uuid.UUID, now: Now, bought: bool) -> None:
    try:
        shopping.tick_item(db, item_id, now, bought=bought)
    except LookupError as error:
        raise HTTPException(status_code=404, detail="There is no such line on the list.") from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail="A food is ticked as a food, so that it comes home.") from error


@router.put("/items/{item_id}/bought", status_code=204)
def tick_item(item_id: uuid.UUID, db: DbSession, now: Now) -> None:
    """Tick a line that is not a food: it is in the basket."""
    _tick_item(db, item_id, now, True)


@router.delete("/items/{item_id}/bought", status_code=204)
def untick_item(item_id: uuid.UUID, db: DbSession, now: Now) -> None:
    """Take that tick back."""
    _tick_item(db, item_id, now, False)
