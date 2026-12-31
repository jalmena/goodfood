"""The week: what the owner ate in the last seven days, and writing down a meal eaten away from the pantry."""

import uuid
from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, model_validator

from goodfood import week
from goodfood.api.deps import Diners, Foods, Now, Recipes, Zone
from goodfood.db.session import DbSession
from goodfood.plates import Plates
from goodfood.week import Found, Week

router = APIRouter(prefix="/api/v1/week", tags=["week"])


def get_plates(request: Request) -> Plates:
    plates: Plates = request.app.state.plates
    return plates


Everyday = Annotated[Plates, Depends(get_plates)]


class Ate(BaseModel):
    """A meal eaten away from the pantry: an everyday plate, one of goodfood's dishes, or just its name."""

    plate: str | None = None
    dish: str | None = None
    vegetarian: bool = False
    text: str | None = Field(default=None, max_length=80)
    #: How many days ago it was eaten. Today, unless said.
    days_ago: int = Field(default=0, ge=0, lt=week.DAYS)
    #: Standard plates of it.
    servings: float = Field(default=1.0, gt=0, le=4)

    @model_validator(mode="after")
    def _one_of_the_three(self) -> Self:
        if sum((self.plate is not None, self.dish is not None, bool((self.text or "").strip()))) != 1:
            raise ValueError("name a plate, a dish or write its name: one of the three")
        return self


class Written(BaseModel):
    id: uuid.UUID


@router.get("")
def read(db: DbSession, foods: Foods, recipes: Recipes, plates: Everyday, people: Diners, now: Now, zone: Zone) -> Week:
    """The last seven days: the meals goodfood knows of and what they add up to, for the owner's goal."""
    owner = next(one for one in people if one.kind == "owner")
    return week.look(db, foods, recipes, plates, now, zone, owner)


@router.get("/plates")
def find(recipes: Recipes, plates: Everyday, q: Annotated[str, Query(min_length=1, max_length=40)]) -> list[Found]:
    """What can be written down under that name: everyday plates, and goodfood's own dishes."""
    return week.find(q, plates, recipes)


@router.post("/meals")
def eat(said: Ate, db: DbSession, recipes: Recipes, plates: Everyday, now: Now, zone: Zone) -> Written:
    """Write down a meal eaten out, or cooked by somebody else. It counts for the week; the pantry is not touched."""
    plate = plates.get(said.plate) if said.plate is not None else None
    if (said.plate is not None and plate is None) or (said.dish is not None and said.dish not in recipes):
        raise HTTPException(status_code=404, detail="There is no such plate or dish.")
    row = week.eat(
        db,
        now,
        zone,
        plate=plate,
        recipe_id=said.dish,
        vegetarian=said.vegetarian,
        text=said.text,
        days_ago=said.days_ago,
        servings=said.servings,
    )
    return Written(id=row.id)


@router.delete("/meals/{meal_id}", status_code=204)
def forget(meal_id: uuid.UUID, db: DbSession, now: Now) -> None:
    """Take back a meal that was written down by mistake. One that is already gone is gone."""
    try:
        week.forget(db, meal_id, now)
    except LookupError:
        return
