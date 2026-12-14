"""Weekly e-mailed reports (SPEC §38)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.errors import NotFound
from ...models.report_schedule import ReportSchedule
from ...services import scheduled_reports
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(prefix="/report-schedules", tags=["reports"])


class ScheduleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report: str
    recipients: list[EmailStr] = Field(min_length=1, max_length=20)
    weekday: int = Field(ge=0, le=6)
    hour: int = Field(ge=0, le=23)


@router.post("", status_code=status.HTTP_201_CREATED)
def create(
    body: ScheduleIn,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    schedule = scheduled_reports.create_schedule(
        db, actor.tenant_id, body.report, [str(r) for r in body.recipients], body.weekday, body.hour, actor.label
    )
    return {"id": schedule.id}


@router.get("")
def list_schedules(
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(ReportSchedule).where(ReportSchedule.tenant_id == actor.tenant_id))
    return [
        {"id": r.id, "report": r.report, "recipients": r.recipients, "weekday": r.weekday, "hour": r.hour,
         "last_sent_at": r.last_sent_at}
        for r in rows
    ]


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    schedule_id: int,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> None:
    row = db.get(ReportSchedule, schedule_id)
    if row is None or row.tenant_id != actor.tenant_id:
        raise NotFound(f"schedule {schedule_id} not found")
    db.delete(row)
    db.commit()
