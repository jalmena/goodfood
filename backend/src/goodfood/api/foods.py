"""The catalogue of foods."""

from typing import Annotated

from fastapi import APIRouter, Query

from goodfood.api.deps import Foods
from goodfood.catalogue import Food

router = APIRouter(prefix="/api/v1/foods", tags=["foods"])


@router.get("")
def search(foods: Foods, q: Annotated[str, Query(min_length=1, max_length=40)]) -> list[Food]:
    """Foods whose name has the text, ignoring case and accents."""
    return foods.search(q)
