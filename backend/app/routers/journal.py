from typing import Any

from fastapi import APIRouter, Depends

from ..auth import require_auth
from ..models import JournalBullet, JournalEntry
from ..services import trip_service

router = APIRouter(prefix="/api/journal", tags=["journal"])


@router.get("")
def list_journal():
    return trip_service.list_journal()


@router.post("", dependencies=[Depends(require_auth)])
def add_journal_entry(entry: JournalEntry):
    return trip_service.add_journal_entry(entry.model_dump(exclude_none=True))


@router.put("/{entry_id}", dependencies=[Depends(require_auth)])
def update_journal_entry(entry_id: str, patch: dict[str, Any]):
    return trip_service.update_journal_entry(entry_id, patch)


@router.post("/{entry_id}/bullets", dependencies=[Depends(require_auth)])
def add_journal_bullets(entry_id: str, bullets: list[JournalBullet]):
    return trip_service.add_journal_bullets(entry_id, [b.model_dump(exclude_none=True) for b in bullets])


@router.delete("/{entry_id}", dependencies=[Depends(require_auth)])
def delete_journal_entry(entry_id: str):
    trip_service.delete_journal_entry(entry_id)
    return {"ok": True}
