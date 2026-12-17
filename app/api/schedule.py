from typing import List, Optional

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import admin_only, any_user
from app.core.database import get_session
from app.domain.errors import ValidationFailed
from app.models import User
from app.schedule.builder import DAYS, PAIRS
from app.services import mappers
from app.services.schedule_service import ScheduleService

router = APIRouter(prefix="/api/schedule", tags=["Розклад"])


@router.get("/meta")
def meta(_: User = Depends(any_user)):
    return {"days": DAYS, "pairs": PAIRS}


@router.get("", response_model=List[schemas.ScheduleEntryOut])
def get_schedule(group_id: Optional[int] = None, teacher_id: Optional[int] = None,
                 session: Session = Depends(get_session), _: User = Depends(any_user)):
    service = ScheduleService(session)
    if group_id:
        entries = service.by_group(group_id)
    elif teacher_id:
        entries = service.by_teacher(teacher_id)
    else:
        raise ValidationFailed("Вкажіть group_id або teacher_id")
    return [mappers.schedule_out(e) for e in entries]


@router.post("", response_model=schemas.ScheduleEntryOut, status_code=201)
def add_entry(data: schemas.ScheduleEntryIn, session: Session = Depends(get_session), _: User = Depends(admin_only)):
    return mappers.schedule_out(ScheduleService(session).add(data))


@router.delete("/{entry_id}", status_code=204)
def delete_entry(entry_id: int, session: Session = Depends(get_session), _: User = Depends(admin_only)):
    ScheduleService(session).delete(entry_id)
    return Response(status_code=204)


@router.post("/generate", response_model=List[schemas.ScheduleEntryOut])
def generate(data: schemas.AutoScheduleIn, session: Session = Depends(get_session), _: User = Depends(admin_only)):
    return [mappers.schedule_out(e) for e in ScheduleService(session).generate(data)]
