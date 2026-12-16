"""Налаштування системи, які змінює адміністратор."""
from typing import Dict

from sqlalchemy.orm import Session

from app.domain.errors import ValidationFailed
from app.domain.gpa import GPA_STRATEGIES
from app.models import SystemSetting
from app.repositories.repositories import SettingRepository

DEFAULTS: Dict[str, str] = {
    "gpa_strategy": "arithmetic",   # метод розрахунку середнього балу
    "pass_threshold": "60",         # мінімальний прохідний бал
    "max_attempts": "3",            # основна спроба + 2 перескладання
}


class SettingsService:
    def __init__(self, session: Session) -> None:
        self.repo = SettingRepository(session)

    def all(self) -> Dict[str, str]:
        values = dict(DEFAULTS)
        values.update({s.key: s.value for s in self.repo.session.query(SystemSetting).all()})
        return values

    def get(self, key: str) -> str:
        setting = self.repo.get(key)
        return setting.value if setting else DEFAULTS[key]

    def get_int(self, key: str) -> int:
        return int(self.get(key))

    def update(self, values: Dict[str, str]) -> Dict[str, str]:
        for key, value in values.items():
            self._validate(key, str(value))
            setting = self.repo.get(key)
            if setting:
                setting.value = str(value)
            else:
                self.repo.add(SystemSetting(key=key, value=str(value)))
        return self.all()

    @staticmethod
    def _validate(key: str, value: str) -> None:
        if key not in DEFAULTS:
            raise ValidationFailed(f"Невідоме налаштування: {key}")
        if key == "gpa_strategy" and value not in GPA_STRATEGIES:
            raise ValidationFailed(f"Невідомий метод розрахунку: {value}")
        if key == "pass_threshold" and not (1 <= _as_int(value) <= 100):
            raise ValidationFailed("Прохідний бал має бути від 1 до 100")
        if key == "max_attempts" and not (1 <= _as_int(value) <= 10):
            raise ValidationFailed("Кількість спроб має бути від 1 до 10")


def _as_int(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise ValidationFailed(f"Очікувалось ціле число, отримано «{value}»")
