from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import admin_only
from app.core.database import get_session
from app.domain.gpa import GPA_STRATEGIES
from app.events.bus import EventBus
from app.events.events import DataChanged
from app.models import User
from app.services.academic_facade import AcademicFacade
from app.services.gpa_service import GpaService
from app.services.settings_service import SettingsService
from app.repositories.repositories import StudentRepository

router = APIRouter(prefix="/api/admin", tags=["Адміністрування"])


@router.get("/dashboard")
def dashboard(session: Session = Depends(get_session), _: User = Depends(admin_only)):
    return AcademicFacade(session).dashboard()


@router.get("/settings", response_model=schemas.SettingsOut)
def get_settings(session: Session = Depends(get_session), _: User = Depends(admin_only)):
    return schemas.SettingsOut(values=SettingsService(session).all(),
                               gpa_strategies={c: s.title for c, s in GPA_STRATEGIES.items()})


@router.put("/settings", response_model=schemas.SettingsOut)
def update_settings(data: schemas.SettingsIn, session: Session = Depends(get_session),
                    _: User = Depends(admin_only)):
    values = SettingsService(session).update(data.values)
    if "gpa_strategy" in data.values:
        # змінено стратегію — перераховуємо середній бал усім студентам
        gpa = GpaService(session)
        for student in StudentRepository(session).list():
            gpa.recalculate(student)
        EventBus().publish(DataChanged("settings"))
    return schemas.SettingsOut(values=values, gpa_strategies={c: s.title for c, s in GPA_STRATEGIES.items()})
