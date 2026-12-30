"""The carta."""

from fastapi import APIRouter

from goodfood import events, kitchen
from goodfood.api.deps import AppSettings, Foods, Now, Recipes, Swaps, Zone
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
    settings: AppSettings,
    now: Now,
    zone: Zone,
    guest: bool = False,
) -> Carta:
    """The carta for today. `guest` says the guest is eating too, which makes every dish vegetarian."""
    log = events.live(db)
    cooked = {
        event.recipe_id: event.at.astimezone(zone).date() for event in log if event.kind == "cooked" and event.recipe_id
    }
    return compose(
        library=recipes,
        catalogue=foods,
        beliefs=derive(log, foods, now, zone),
        today=now.astimezone(zone).date(),
        guest=settings.sample_guest,
        guest_eats=guest,
        kitchen=settings.equipment,
        cooked=cooked,
        portions=kitchen.portions(db),
        stand_ins=stand_ins,
    )
