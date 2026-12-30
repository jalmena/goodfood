"""The carta."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from goodfood import events, kitchen
from goodfood.api.deps import AppSettings, Diners, Foods, Now, Recipes, Swaps, Zone
from goodfood.beliefs import derive
from goodfood.carta import Carta, compose
from goodfood.db.session import DbSession

router = APIRouter(prefix="/api/v1/carta", tags=["carta"])


@router.get("")
def carta(
    db: DbSession,
    foods: Foods,
    recipes: Recipes,
    stand_ins: Swaps,
    people: Diners,
    settings: AppSettings,
    now: Now,
    zone: Zone,
    guests: Annotated[list[uuid.UUID] | None, Query()] = None,
    guest: bool = False,
) -> Carta:
    """The carta for today, for the owner and the guests named in `guests`.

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
        kitchen=settings.equipment,
        cooked=cooked,
        stand_ins=stand_ins,
    )
