"""Узагальнений репозиторій (PoEAA Repository; GRASP Pure Fabrication).

Ізолює доменну логіку та сервіси від деталей SQLAlchemy: сервіси залежать
від абстракції «колекції сутностей», а не від конкретних запитів (DIP).
"""
from typing import Generic, List, Optional, Type, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.domain.errors import NotFound

T = TypeVar("T", bound=Base)


class Repository(Generic[T]):
    model: Type[T]
    entity_title: str = "Запис"

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id) -> Optional[T]:
        return self.session.get(self.model, entity_id)

    def get_or_404(self, entity_id) -> T:
        entity = self.get(entity_id)
        if entity is None:
            raise NotFound(f"{self.entity_title} з id={entity_id} не знайдено")
        return entity

    def list(self) -> List[T]:
        return list(self.session.scalars(select(self.model).order_by(self.model.id)))

    def add(self, entity: T) -> T:
        self.session.add(entity)
        self.session.flush()
        return entity

    def delete(self, entity: T) -> None:
        self.session.delete(entity)
        self.session.flush()
