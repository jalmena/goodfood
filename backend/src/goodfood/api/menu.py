"""The menu."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from goodfood import events, kitchen
from goodfood.api.deps import AppSettings, Diners, Foods, Lean, Now, Recipes, Swaps, Zone
from goodfood.beliefs import derive
from goodfood.db.session import DbSession
from goodfood.menu import Menu, compose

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
    )
