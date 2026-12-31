"""The diners: who eats at this home, and what each of them is like at the table."""

import uuid

from fastapi import APIRouter, HTTPException

from goodfood import diners
from goodfood.api.deps import Diners, Foods, Now, Zone
from goodfood.db.session import DbSession
from goodfood.diners import Diner, Profile

router = APIRouter(prefix="/api/v1/diners", tags=["diners"])


class Guest(Profile):
    """A diner as the owner describes them, and how long a guest is here for."""

    #: Whether a guest is here just today or comes often. Left unsaid, a new guest comes often and a known
    #: one stays as they were.
    just_today: bool | None = None


def _checked(profile: Profile, foods: Foods) -> Profile:
    """A profile whose dislikes are foods goodfood knows. Anything else could never be kept off a plate."""
    unknown = [food for food in profile.dislikes if food not in foods]
    if unknown:
        raise HTTPException(status_code=422, detail=f"There is no food called {unknown[0]!r} in the catalogue.")
    return profile


@router.get("")
def everyone(people: Diners) -> list[Diner]:
    """Everybody who eats here: the owner first, then the guests."""
    return people


@router.post("")
def add(guest: Guest, people: Diners, db: DbSession, foods: Foods, now: Now, zone: Zone) -> Diner:
    """A new guest: one who comes often, or one who is here just today and is gone from the list tomorrow."""
    today = now.astimezone(zone).date()
    try:
        return diners.add(db, _checked(guest, foods), now, today, just_today=bool(guest.just_today))
    except ValueError as error:
        raise HTTPException(status_code=409, detail="This home keeps no more guests than it has.") from error


@router.put("/{diner_id}")
def change(
    diner_id: uuid.UUID, guest: Guest, people: Diners, db: DbSession, foods: Foods, now: Now, zone: Zone
) -> Diner:
    """Say something else about a diner: how they eat, how much, what for, and what they must not be served."""
    today = now.astimezone(zone).date()
    try:
        return diners.change(db, diner_id, _checked(guest, foods), now, today, just_today=guest.just_today)
    except LookupError as error:
        raise HTTPException(status_code=404, detail="There is no such diner.") from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail="The owner of this goodfood is here every day.") from error


@router.delete("/{diner_id}", status_code=204)
def remove(diner_id: uuid.UUID, people: Diners, db: DbSession, now: Now) -> None:
    """A guest who no longer comes. The owner cannot be removed."""
    try:
        diners.remove(db, diner_id, now)
    except LookupError as error:
        raise HTTPException(status_code=404, detail="There is no such diner.") from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail="The owner of this goodfood stays.") from error
