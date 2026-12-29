"""The carta."""

from fastapi import APIRouter

from goodfood.api.deps import AppSettings
from goodfood.carta import Carta, sample_carta

router = APIRouter(prefix="/api/v1/carta", tags=["carta"])


@router.get("")
def carta(settings: AppSettings, guest: bool = False) -> Carta:
    """The carta for today. `guest` says the guest is eating too, which makes every dish vegetarian."""
    return sample_carta(settings.sample_guest, guest)
