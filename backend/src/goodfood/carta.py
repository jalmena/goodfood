"""The carta: the open menu of dishes for the coming days.

Slice 0 serves a sample written by hand, so the screen can be built and judged. It becomes real when
recipes and beliefs about what is at home exist (see ARCHITECTURE.md).
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel

ReasonKind = Literal["good", "food", "plain"]


class Dish(BaseModel):
    id: str
    name: str
    #: Minutes of hands-on work, and the whole time when it differs.
    hands_on_min: int
    total_min: int | None = None
    #: Why the dish is on the carta. "good" is about using up, balance or season; "food" about appetite.
    reason: str
    reason_kind: ReasonKind = "plain"
    #: How much of the dish is already at home, from 0 to 1.
    have: float = 1.0
    #: Whether it uses something that will spoil soon.
    soon: bool = False


class Carta(BaseModel):
    day: date
    #: Days of good eating the home holds, and how they split.
    days: int
    fresh_days: int
    pantry_days: int
    guest: str
    guest_eats: bool
    season: list[str]
    dishes: list[Dish]
    #: True while the carta is the hand-written sample and knows nothing of the real pantry.
    sample: bool = True


def sample_carta(guest: str, guest_eats: bool) -> Carta:
    """A winter carta for one cook and a vegetarian guest who may or may not come."""
    dishes = [
        Dish(
            id="salsa-verde",
            name="Alubias blancas en salsa verde" if guest_eats else "Merluza en salsa verde",
            hands_on_min=15,
            total_min=25,
            reason="La merluza, hoy al congelador" if guest_eats else "La merluza es de hoy",
            reason_kind="good",
            soon=True,
        ),
        Dish(
            id="alcachofas",
            name="Alcachofas salteadas con huevo",
            hands_on_min=15,
            reason="Las alcachofas llevan cuatro días",
            reason_kind="good",
            soon=True,
        ),
        Dish(
            id="curri-verde",
            name="Curri verde de tofu con brócoli" if guest_eats else "Curri verde de pollo con brócoli",
            hands_on_min=15,
            reason="El pollo aguanta hasta el miércoles" if guest_eats else f"Con tofu si viene {guest}",
        ),
        Dish(
            id="dal",
            name="Dal de lentejas rojas con espinacas",
            hands_on_min=10,
            total_min=30,
            reason="Vas corto de legumbre",
            reason_kind="good",
        ),
        Dish(
            id="coliflor",
            name="Coliflor al Dual Crisp con tahini",
            hands_on_min=10,
            total_min=25,
            reason="Nueva para ti",
            reason_kind="food",
        ),
        Dish(
            id="tacos",
            name="Tacos de frijoles y calabaza asada",
            hands_on_min=15,
            reason="Faltan tortillas",
            have=0.55,
        ),
    ]
    return Carta(
        day=date.today(),
        days=5,
        fresh_days=3,
        pantry_days=2,
        guest=guest,
        guest_eats=guest_eats,
        season=["alcachofa", "coliflor", "calabaza", "naranja"],
        dishes=dishes,
    )
