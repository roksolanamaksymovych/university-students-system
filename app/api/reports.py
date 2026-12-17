from typing import Optional

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import staff_only
from app.core.database import get_session
from app.models import User
from app.reports.exporters import exporter_for
from app.reports.factory import ReportFactory

router = APIRouter(prefix="/api/reports", tags=["Звіти"])


def _params(course, faculty_id, semester, group_id, status):
    return {"course": course, "faculty_id": faculty_id, "semester": semester, "group_id": group_id, "status": status}


@router.get("")
def available(_: User = Depends(staff_only)):
    return ReportFactory.available()


@router.get("/{code}", response_model=schemas.ReportOut)
def build(code: str, course: Optional[str] = None, faculty_id: Optional[str] = None, semester: Optional[str] = None,
          group_id: Optional[str] = None, status: Optional[str] = None,
          session: Session = Depends(get_session), _: User = Depends(staff_only)):
    data = ReportFactory.create(code).generate(session, _params(course, faculty_id, semester, group_id, status))
    return schemas.ReportOut(**data.__dict__)


@router.get("/{code}/export")
def export(code: str, format: str = "csv", course: Optional[str] = None, faculty_id: Optional[str] = None,
           semester: Optional[str] = None, group_id: Optional[str] = None, status: Optional[str] = None,
           session: Session = Depends(get_session), _: User = Depends(staff_only)):
    exporter = exporter_for(format)
    data = ReportFactory.create(code).generate(session, _params(course, faculty_id, semester, group_id, status))
    file = exporter.export(data)
    return Response(content=file.content, media_type=file.media_type,
                    headers={"Content-Disposition": f'attachment; filename="{code}.{file.extension}"'})
