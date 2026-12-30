"""The catalogue of foods."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from goodfood import kitchen
from goodfood.api.deps import Foods, Now
from goodfood.catalogue import Catalogue, Food, alphabetical
from goodfood.db.session import DbSession
from goodfood.events import Place

router = APIRouter(prefix="/api/v1/foods", tags=["foods"])


@router.get("")
def search(foods: Foods, q: Annotated[str | None, Query(min_length=1, max_length=40)] = None) -> list[Food]:
    """Foods whose name has the text, ignoring case and accents. Without a text, everything a kitchen is asked about.

    The whole list comes by name, so the screens that group it show each group in alphabetical order.
    """
    return sorted(foods.offered(), key=lambda food: alphabetical(food.name)) if q is None else foods.search(q)


class Kept(BaseModel):
    place: Place


@router.put("/{food_id}/place")
def keep(food_id: str, said: Kept, request: Request, db: DbSession, now: Now) -> Food:
    """Say where this household keeps a food. What goodfood believes about it follows: its zone and its shelf life."""
    shipped: Catalogue = request.app.state.catalogue
    food = shipped.get(food_id)
    if food is None:
        raise HTTPException(status_code=404, detail="There is no such food in the catalogue.")
    kitchen.keep(db, food, said.place, now)
    return kitchen.its_catalogue(db, shipped)[food_id]
