"""Everyday plates: what somebody eats out, or out of a lunchbox somebody else filled.

They exist for the week's compass and nothing else. A plate is a standard one, written down ahead of time in
library/plates.toml: either a dish read whole from the composition table, or a list of the foods of the
catalogue that go into it. The owner types a name, picks the plate, and the week counts it; the pantry does
not hear of it.
"""

import tomllib
from collections.abc import Iterator
from importlib import resources
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from goodfood.catalogue import Catalogue, fold

#: What a meal can count as in the week.
Trait = Literal["legumes", "fish", "oily-fish", "poultry", "red-meat", "processed-meat", "vegetables", "fruit"]


class Plate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
    name: str = Field(min_length=1)
    #: Other names it is found by.
    also: tuple[str, ...] = ()
    #: Read whole from the table: the dish there, its protein in 100 g, and what a standard plate weighs.
    ciqual: int | None = Field(default=None, gt=0)
    protein_g: float | None = Field(default=None, ge=0, le=100)
    grams: float | None = Field(default=None, gt=0)
    #: What it counts as. For a plate made of foods, only what the catalogue has no food for.
    has: tuple[Trait, ...] = ()
    #: The plant foods in a plate read whole from the table, by their id in the catalogue.
    plants: tuple[str, ...] = ()
    #: Or made of foods: those of the catalogue in a standard plate, each in its own unit.
    made_of: dict[str, float] = {}

    @model_validator(mode="after")
    def _one_way_or_the_other(self) -> Self:
        from_the_table = (self.ciqual, self.protein_g, self.grams)
        whole = all(value is not None for value in from_the_table)
        if whole == bool(self.made_of) or (not whole and any(value is not None for value in from_the_table)):
            raise ValueError("a plate is read whole from the table, with its weight, or made of foods: one of the two")
        if self.made_of and self.plants:
            raise ValueError("a plate made of foods names its plants by being made of them")
        if any(amount <= 0 for amount in self.made_of.values()):
            raise ValueError("a plate holds a positive amount of each of its foods")
        return self


class Plates:
    def __init__(self, plates: list[Plate]) -> None:
        self._plates = {plate.id: plate for plate in plates}

    def __getitem__(self, plate_id: str) -> Plate:
        return self._plates[plate_id]

    def __iter__(self) -> Iterator[Plate]:
        return iter(self._plates.values())

    def __len__(self) -> int:
        return len(self._plates)

    def get(self, plate_id: str) -> Plate | None:
        return self._plates.get(plate_id)

    def search(self, text: str, limit: int = 8) -> list[Plate]:
        """Plates whose name, or one of the names they also go by, has the text. Those that begin with it come first."""
        wanted = fold(text)
        if not wanted:
            return []
        found = []
        for plate in self:
            names = [fold(name) for name in (plate.name, *plate.also)]
            if any(wanted in name for name in names):
                begins = any(name.startswith(wanted) for name in names)
                found.append((not fold(plate.name).startswith(wanted), not begins, fold(plate.name), plate))
        return [plate for *_, plate in sorted(found, key=lambda entry: entry[:3])][:limit]


def load_plates(catalogue: Catalogue, path: Path | None = None) -> Plates:
    """Read the plates that ship with goodfood, or the file given. Refuses a file with a mistake in it."""
    if path is None:
        text = resources.files("goodfood").joinpath("library", "plates.toml").read_text(encoding="utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    plates = []
    for plate_id, fields in tomllib.loads(text).items():
        try:
            plate = Plate.model_validate({"id": plate_id, **fields})
        except ValidationError as error:
            problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'plate'}: {e['msg']}" for e in error.errors())
            raise ValueError(f"the plate {plate_id!r} is not right: {problems}") from error
        unknown = [food for food in (*plate.made_of, *plate.plants) if food not in catalogue]
        if unknown:
            raise ValueError(f"the plate {plate_id!r} is not right: {unknown[0]!r} is not in the catalogue")
        plates.append(plate)
    return Plates(plates)
