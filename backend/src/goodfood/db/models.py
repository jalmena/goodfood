"""The tables."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from goodfood.db.base import Base
from goodfood.db.types import UTCDateTime, utcnow
from goodfood.ids import uuid7


class Event(Base):
    """One thing that happened to the food at home. Rows are added and never changed (see goodfood.events)."""

    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    #: Events written together are taken back together: one cooking, one receipt, one answer.
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    kind: Mapped[str] = mapped_column(String(16))
    #: When it happened in the kitchen, which can be before goodfood heard of it.
    at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    #: How goodfood came to know: by hand, the shopping list, a receipt, dictation, cooking, a review.
    source: Mapped[str] = mapped_column(String(16))
    #: A food of the catalogue, by its id. Foods live in files, so this is not a foreign key.
    food_id: Mapped[str | None] = mapped_column(String(64), index=True)
    #: In the food's own unit (grams, millilitres or pieces). Empty when nobody said how much.
    amount: Mapped[float | None]
    #: What was seen, when it was judged by eye: none, low, some or plenty.
    level: Mapped[str | None] = mapped_column(String(8))
    place: Mapped[str | None] = mapped_column(String(16))
    recipe_id: Mapped[str | None] = mapped_column(String(64))
    portions: Mapped[float | None]
    #: For an undo: the group it takes back.
    undoes: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSON)
