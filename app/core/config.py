"""Конфігурація застосунку (Singleton).

Значення читаються зі змінних середовища один раз при першому зверненні.
"""
import os
from pathlib import Path

from app.core.singleton import SingletonMeta

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class AppConfig(metaclass=SingletonMeta):
    def __init__(self) -> None:
        self.app_name: str = "Система обліку студентів ВНЗ"
        self.database_url: str = os.getenv(
            "DATABASE_URL", f"sqlite:///{BASE_DIR / 'university.db'}"
        )
        self.secret_key: str = os.getenv("SECRET_KEY", "dev-secret-change-me")
        self.token_ttl_seconds: int = int(os.getenv("TOKEN_TTL", str(60 * 60 * 8)))
        self.frontend_dir: Path = BASE_DIR / "frontend"
