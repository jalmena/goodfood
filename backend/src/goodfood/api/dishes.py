"""A dish: reading it, and saying it was cooked."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from goodfood import dishes, events, kitchen, verdicts, words
from goodfood.api.deps import Diners, Foods, Now, Recipes, Swaps, Zone
from goodfood.beliefs import derive
from goodfood.db.session import DbSession
from goodfood.diners import Table, at_table, version_for
from goodfood.dishes import Page
from goodfood.events import Level
from goodfood.recipes import Recipe
from goodfood.verdicts import Remark

router = APIRouter(prefix="/api/v1/dishes", tags=["dishes"])

#: Nobody cooks for more than this at home; it keeps a slip of the finger from emptying the pantry.
MOST_PORTIONS = 12

#: The foods a cooking asks about at most, and the order it asks in: what there is least of comes first.
MOST_ASKED = 6
SCARCEST_FIRST: tuple[Level, ...] = ("low", "some", "plenty")

#: The guests who eat, by their id. In the address it reads `?guests=…&guests=…`.
Guests = Annotated[list[uuid.UUID] | None, Query()]


class Cooked(BaseModel):
    """The dish was cooked. Without a number, a meal for each of those who ate, as this household cooks."""

    portions: float | None = Field(default=None, gt=0, le=MOST_PORTIONS)
    vegetarian: bool = False
    #: The guests who ate it with the owner.
    guests: list[uuid.UUID] = []


class Used(BaseModel):
    """A food the dish took, and how much of it goodfood believes is left: the one to ask about."""

    food_id: str
    name: str
    left: Level


class Made(BaseModel):
    """A cooking: the group of events to take back if it was said by mistake, and what may be said of it."""

    group_id: uuid.UUID
    #: What the dish took that goodfood still counts on, the scarcest first. Has any of it run out?
    used: list[Used] = []
    #: What may be remembered for the next time.
    remarks: list[Remark] = []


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
    people: Diners,
    vegetarian: bool = False,
    portions: Annotated[float | None, Query(gt=0, le=MOST_PORTIONS)] = None,
    guests: Guests = None,
) -> Page:
    """The dish as the cook reads it, with what is at home marked.

    It is for those who eat: the owner, and the guests named. `portions` counts meals, one for each of them
    unless more are asked for, and each is the size of whoever eats it. The dish comes in the version asked
    for, or in its vegetarian one when somebody at the table needs it.
    """
    recipe = _recipe(recipes, dish_id)
    table = at_table(people, guests or ())
    avoid = table.avoid(foods)
    meals = portions or table.seats(kitchen.portions(db))
    log = events.live(db)
    cooked_here = any(event.kind == "cooked" and event.recipe_id == dish_id for event in log)
    last = verdicts.last_time(log, verdicts.heard(db, log), dish_id)
    beliefs = derive(log, foods, now, zone)
    return dishes.page(
        recipe,
        foods,
        beliefs,
        vegetarian=vegetarian or bool(version_for(recipe, avoid)),
        portions=table.portions(meals),
        cooked_here=cooked_here,
        stand_ins=stand_ins,
        avoid=avoid,
        meals=meals,
        sized=_sized(table),
        last_time=words.last_time(last.liking, last.remarks) if last is not None else None,
    )


def _sized(table: Table) -> str | None:
    return words.sized(table.owner.appetite, [(guest.name, guest.appetite) for guest in table.guests])


@router.post("/{dish_id}/cooked")
def cooked(
    dish_id: str,
    said: Cooked,
    db: DbSession,
    foods: Foods,
    recipes: Recipes,
    stand_ins: Swaps,
    people: Diners,
    now: Now,
    zone: Zone,
) -> Made:
    """It was cooked: the pantry gives up what the dish took, for the meals said and those who ate them."""
    recipe = _recipe(recipes, dish_id)
    table = at_table(people, said.guests)
    avoid = table.avoid(foods)
    beliefs = derive(events.live(db), foods, now, zone)
    meals = said.portions or table.seats(kitchen.portions(db))
    whole = table.portions(meals)
    theirs = sum(guest.appetite for guest in table.guests[: max(0, int(meals) - 1)])
    group = dishes.cook(
        db,
        recipe,
        foods,
        beliefs,
        now,
        vegetarian=said.vegetarian or bool(version_for(recipe, avoid)),
        portions=whole,
        stand_ins=stand_ins,
        avoid=avoid,
        # What the owner ate of it, in the portions the recipe is written for: the week is theirs.
        table={"meals": meals, "guests": [str(guest.id) for guest in table.guests], "mine": whole - theirs},
    )
    log = events.live(db)
    left = derive(log, foods, now, zone)
    took = dict.fromkeys(
        event.food_id for event in log if event.group_id == group and event.kind == "used" and event.food_id
    )
    used = [
        Used(food_id=food_id, name=foods[food_id].name, left=left[food_id].level)
        for food_id in took
        if food_id in left and left[food_id].level != "none"
    ]
    used.sort(key=lambda one: SCARCEST_FIRST.index(one.left))
    return Made(group_id=group, used=used[:MOST_ASKED], remarks=verdicts.remarks_for(recipe))
