"""Підключення до БД (Singleton).

`Database` інкапсулює SQLAlchemy engine та фабрику сесій. Завдяки Singleton
усі репозиторії працюють з одним пулом з'єднань.
"""
from typing import Iterator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import AppConfig
from app.core.singleton import SingletonMeta


class Base(DeclarativeBase):
    """Базовий клас для всіх ORM-моделей."""


class Database(metaclass=SingletonMeta):
    def __init__(self, url: Optional[str] = None) -> None:
        self.url = url or AppConfig().database_url
        connect_args = {"check_same_thread": False} if self.url.startswith("sqlite") else {}
        self.engine = create_engine(self.url, connect_args=connect_args, future=True)
        if self.url.startswith("sqlite"):
            event.listen(self.engine, "connect", _enable_sqlite_fk)
        self._session_factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)

    def drop_all(self) -> None:
        Base.metadata.drop_all(self.engine)

    def session(self) -> Session:
        return self._session_factory()


def _enable_sqlite_fk(dbapi_conn, _record) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def get_session() -> Iterator[Session]:
    """FastAPI-залежність: одна сесія на HTTP-запит (Unit of Work)."""
    session = Database().session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
