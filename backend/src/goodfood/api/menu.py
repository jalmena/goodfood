"""The menu."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from goodfood import events, kitchen, verdicts
from goodfood.api.deps import AppSettings, Diners, Foods, Lean, Now, Recipes, Swaps, Zone
from goodfood.beliefs import derive
from goodfood.db.models import Event
from goodfood.db.session import DbSession
from goodfood.menu import Ask, Menu, compose

router = APIRouter(prefix="/api/v1/menu", tags=["menu"])


@router.get("")
def menu(
    db: DbSession,
    foods: Foods,
    recipes: Recipes,
    stand_ins: Swaps,
    people: Diners,
    settings: AppSettings,
    leaning: Lean,
    now: Now,
    zone: Zone,
    guests: Annotated[list[uuid.UUID] | None, Query()] = None,
    guest: bool = False,
) -> Menu:
    """The menu for today, for the owner and the guests named in `guests`.

    Every dish comes in the version the whole table can eat. `guest` says every guest eats: it is what a page
    loaded before diners had profiles still asks.
    """
    eating = [one.id for one in people if one.kind == "guest"] if guest else (guests or [])
    log = events.live(db)
    cooked = {
        event.recipe_id: event.at.astimezone(zone).date() for event in log if event.kind == "cooked" and event.recipe_id
    }
    said = verdicts.heard(db, log)
    return compose(
        library=recipes,
        catalogue=foods,
        beliefs=derive(log, foods, now, zone),
        today=now.astimezone(zone).date(),
        diners=people,
        eating=eating,
        meals=kitchen.portions(db),
        kitchen=kitchen.equipment(db, settings.equipment),
        cooked=cooked,
        stand_ins=stand_ins,
        leaning=leaning,
        liked=verdicts.liked(log, said, zone),
        ask=_to_ask(verdicts.to_ask(log, said, now), recipes),
    )


def _to_ask(cooking: Event | None, recipes: Recipes) -> Ask | None:
    """The dish the menu asks about, by the name it was cooked under."""
    if cooking is None or cooking.recipe_id is None:
        return None
    recipe = recipes.get(cooking.recipe_id)
    name = (cooking.detail or {}).get("name") or (recipe.name if recipe is not None else None)
    return Ask(group_id=cooking.group_id, dish_id=cooking.recipe_id, name=name) if name else None
