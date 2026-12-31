"""How the backups are."""

from fastapi import APIRouter, Request

from goodfood import backup
from goodfood.api.deps import AppSettings, Now
from goodfood.backup import Status

router = APIRouter(prefix="/api/v1/backups", tags=["backups"])


@router.get("")
def read(request: Request, settings: AppSettings, now: Now) -> Status:
    """When the last backup was written, how many are kept, and whether a night went by without one."""
    return backup.status(settings, now, failed=request.app.state.backup_failed)
