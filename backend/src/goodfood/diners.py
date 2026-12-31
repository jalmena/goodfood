"""The diners: who eats at this home, how, how much and what for.

The owner and each guest who comes often have a profile. It says their way of eating and their allergies,
which are limits no dish may cross; what they would rather not find on the plate; how much they eat, measured
against the portion a recipe is written for; and what they want from their food, which the weekly compass
follows. A guest added on the spot has a profile like any other, for one day: the day after, they are no
longer listed, and nobody has to take them away.

Who sits down to a meal is a table. A dish is cooked for the table: in the version everybody at it can eat,
without anything anybody is allergic to, and in the amount they eat between them.
"""

import uuid
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from typing import Literal, Self, cast, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from goodfood.catalogue import DIETS, Allergen, Catalogue, Diet
from goodfood.db.models import DinerRow
from goodfood.ids import uuid7
from goodfood.recipes import Recipe

Kind = Literal["owner", "guest"]
#: What somebody wants from their food: to stay well, to stay as they are, to lose fat or to gain muscle.
Goal = Literal["health", "maintain", "lose", "gain"]
#: How much somebody eats, against the portion a recipe is written for.
APPETITES: tuple[float, ...] = (0.75, 1.0, 1.25, 1.5, 2.0)
#: The guests a home keeps a profile for. More than this is a restaurant.
MOST_GUESTS = 8


class Profile(BaseModel):
    """What can be said about somebody who eats here."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1, max_length=40)
    diet: Diet = "omnivore"
    appetite: float = 1.0
    goal: Goal = "health"
    allergies: tuple[Allergen, ...] = ()
    #: Foods they would rather not find on the plate, by the catalogue's id.
    dislikes: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _sensible(self) -> Self:
        if self.appetite not in APPETITES:
            raise ValueError(f"an appetite is one of {', '.join(str(size) for size in APPETITES)}")
        if not self.name.strip():
            raise ValueError("a diner has a name")
        if len(set(self.allergies)) != len(self.allergies) or len(set(self.dislikes)) != len(self.dislikes):
            raise ValueError("an allergy or a dislike is named once")
        return self


class Diner(Profile):
    id: uuid.UUID
    kind: Kind
    #: The one day a guest added on the spot is here for. Nothing for the owner and for a guest who comes often.
    only_on: date | None = None


def _diner(row: DinerRow) -> Diner:
    return Diner(
        id=row.id,
        kind=cast(Kind, row.kind),
        only_on=row.only_on,
        name=row.name,
        diet=cast(Diet, row.diet if row.diet in DIETS else "omnivore"),
        appetite=row.appetite if row.appetite in APPETITES else 1.0,
        goal=cast(Goal, row.goal if row.goal in get_args(Goal) else "health"),
        allergies=tuple(cast(Allergen, one) for one in row.allergies if one in get_args(Allergen)),
        dislikes=tuple(row.dislikes),
    )


def _rows(db: Session, today: date) -> Sequence[DinerRow]:
    """Whoever eats here as of today. A guest who came for one day is gone the day after, with nothing to tidy."""
    return db.scalars(
        select(DinerRow)
        .where(DinerRow.removed_at.is_(None), or_(DinerRow.only_on.is_(None), DinerRow.only_on >= today))
        .order_by(DinerRow.kind.desc(), DinerRow.created_at)
    ).all()


def _write(row: DinerRow, profile: Profile, now: datetime) -> None:
    row.name = " ".join(profile.name.split())
    row.diet, row.appetite, row.goal = profile.diet, profile.appetite, profile.goal
    row.allergies, row.dislikes = list(profile.allergies), list(profile.dislikes)
    row.updated_at = now


def everyone(
    db: Session, now: datetime, zone: tzinfo, *, owner_name: str, first_guest: str | None = None
) -> list[Diner]:
    """Who eats at this home: the owner first, then the guests in the order they were added.

    The first time it is asked, the owner's profile is made from the name of the account. If the server was
    started with the name of a guest who comes often, that guest is made too, as a vegetarian: it is the
    guest the product was first built around. `zone` is where the household's days begin and end, which is
    what says whether a guest for one day is still here.
    """
    today = now.astimezone(zone).date()
    rows = list(_rows(db, today))
    if not any(row.kind == "owner" for row in rows):
        owner = DinerRow(id=uuid7(), kind="owner", created_at=now)
        _write(owner, Profile(name=owner_name), now)
        db.add(owner)
        if first_guest and first_guest.strip() and not rows:
            guest = DinerRow(id=uuid7(), kind="guest", created_at=now)
            _write(guest, Profile(name=first_guest, diet="vegetarian"), now)
            db.add(guest)
        db.flush()
        rows = list(_rows(db, today))
    return [_diner(row) for row in rows]


def add(db: Session, profile: Profile, now: datetime, today: date, *, just_today: bool = False) -> Diner:
    """A new guest: one who comes often, or one who is here just today and leaves the list by themselves."""
    if sum(row.kind == "guest" for row in _rows(db, today)) >= MOST_GUESTS:
        raise ValueError(f"a home keeps a profile for {MOST_GUESTS} guests at most")
    row = DinerRow(id=uuid7(), kind="guest", created_at=now, only_on=today if just_today else None)
    _write(row, profile, now)
    db.add(row)
    db.flush()
    return _diner(row)


def _row(db: Session, diner_id: uuid.UUID) -> DinerRow:
    row = db.get(DinerRow, diner_id)
    if row is None or row.removed_at is not None:
        raise LookupError("there is no such diner")
    return row


def change(
    db: Session, diner_id: uuid.UUID, profile: Profile, now: datetime, today: date, *, just_today: bool | None = None
) -> Diner:
    """Say something else about a diner.

    `just_today` says whether a guest is here for today alone or comes often; left unsaid, that stays as it was.
    """
    row = _row(db, diner_id)
    if just_today and row.kind == "owner":
        raise ValueError("the owner of this goodfood is here every day")
    _write(row, profile, now)
    if just_today is not None:
        row.only_on = today if just_today else None
    db.flush()
    return _diner(row)


def remove(db: Session, diner_id: uuid.UUID, now: datetime) -> None:
    """A guest who no longer comes. The owner stays."""
    row = _row(db, diner_id)
    if row.kind == "owner":
        raise ValueError("the owner of this goodfood cannot be removed from it")
    row.removed_at = now
    db.flush()


@dataclass(frozen=True)
class Table:
    """Who sits down to a meal: the owner, and the guests who eat with them."""

    owner: Diner
    guests: tuple[Diner, ...] = ()

    @property
    def everyone(self) -> tuple[Diner, ...]:
        return (self.owner, *self.guests)

    @property
    def diet(self) -> Diet:
        """The strictest way of eating at the table: what everybody can eat."""
        return min((diner.diet for diner in self.everyone), key=DIETS.index)

    @property
    def allergens(self) -> frozenset[str]:
        return frozenset(allergen for diner in self.everyone for allergen in diner.allergies)

    @property
    def dislikes(self) -> frozenset[str]:
        return frozenset(food for diner in self.everyone for food in diner.dislikes)

    def seats(self, meals: int = 1) -> int:
        """How many meals are cooked: that many for the owner, and one for each guest."""
        return meals + len(self.guests)

    def portions(self, seats: float) -> float:
        """What that many meals come to, in the portions a recipe is written for.

        The first meal is the owner's, then one for each guest, and any more are the owner's again: somebody
        who cooks three meals alone cooks three of their own size.
        """
        sizes = [diner.appetite for diner in self.everyone]
        whole = int(seats)
        if whole < len(sizes):
            return sum(sizes[:whole]) + (seats - whole) * sizes[whole]
        return sum(sizes) + (seats - len(sizes)) * self.owner.appetite

    def avoid(self, catalogue: Catalogue) -> frozenset[str]:
        """The foods no dish for this table may hold: what somebody is allergic to, does not eat or dislikes."""
        limits = self.allergens
        diet = self.diet
        barred = {food.id for food in catalogue if not food.suits(diet) or limits.intersection(food.contains)}
        return frozenset(barred | self.dislikes)


def at_table(diners: Sequence[Diner], eating: Collection[uuid.UUID] | None = None) -> Table:
    """The table for a meal: the owner, and of the guests those who eat. Without a list, everybody."""
    owner = next(diner for diner in diners if diner.kind == "owner")
    guests = tuple(diner for diner in diners if diner.kind == "guest" and (eating is None or diner.id in eating))
    return Table(owner, guests)


def version_for(recipe: Recipe, avoid: Collection[str]) -> bool | None:
    """Which version of a dish a table can eat: as it is written (False), its vegetarian one (True), or none.

    A version with anything the table avoids is out, even when the ingredient is optional: an allergy is not
    something to leave to a cook's memory.
    """
    for vegetarian in (False, True) if recipe.vegetarian is not None else (False,):
        if not any(ingredient.food in avoid for ingredient in recipe.version(vegetarian).ingredients):
            return vegetarian
    return None
