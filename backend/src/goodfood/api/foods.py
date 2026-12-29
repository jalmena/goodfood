"""The catalogue of foods."""

from typing import Annotated

from fastapi import APIRouter, Query

from goodfood.api.deps import Foods
from goodfood.catalogue import Food

router = APIRouter(prefix="/api/v1/foods", tags=["foods"])


@router.get("")
def search(foods: Foods, q: Annotated[str | None, Query(min_length=1, max_length=40)] = None) -> list[Food]:
    """Foods whose name has the text, ignoring case and accents. Without a text, the whole catalogue."""
    return list(foods) if q is None else foods.search(q)
