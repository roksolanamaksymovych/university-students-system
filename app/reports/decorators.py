"""Декоратори звітів — GoF Decorator.

``ReportDecorator`` має той самий інтерфейс, що й ``Report``, і обгортає
інший звіт, додаючи поведінку без зміни класів звітів:

* ``CachedReport`` — кешує результат за параметрами; кеш скидається
  підписником шини подій при зміні оцінок чи довідників (див. ReportCacheInvalidator);
* ``TimedReport`` — додає до підсумку час формування звіту.

Декоратори комбінуються: ``TimedReport(CachedReport(GroupPerformanceReport()))``.
"""
import threading
import time
from dataclasses import replace
from typing import Any, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.singleton import SingletonMeta
from app.events.bus import DomainEvent, EventListener
from app.reports.base import Params, Report, ReportData


class ReportCache(metaclass=SingletonMeta):
    """Сховище кешу звітів (Singleton, спільне для всіх запитів)."""

    def __init__(self) -> None:
        self._data: Dict[Tuple, ReportData] = {}
        self._lock = threading.Lock()
        self.hits = 0

    def get(self, key: Tuple) -> Optional[ReportData]:
        with self._lock:
            value = self._data.get(key)
            if value is not None:
                self.hits += 1
            return value

    def put(self, key: Tuple, value: ReportData) -> None:
        with self._lock:
            self._data[key] = value

    def clear(self) -> None:
        with self._lock:
            self._data.clear()

    def __len__(self) -> int:
        return len(self._data)


class ReportDecorator(Report):
    def __init__(self, wrapped: Report) -> None:
        self._wrapped = wrapped
        self.code, self.title, self.columns = wrapped.code, wrapped.title, wrapped.columns

    def generate(self, session: Session, params: Optional[Params] = None) -> ReportData:
        return self._wrapped.generate(session, params)

    # кроки шаблонного методу делегуються обгорнутому звіту
    def collect(self, session: Session, params: Params) -> Any:
        return self._wrapped.collect(session, params)

    def build_rows(self, raw: Any, params: Params):
        return self._wrapped.build_rows(raw, params)


class CachedReport(ReportDecorator):
    def __init__(self, wrapped: Report, cache: Optional[ReportCache] = None) -> None:
        super().__init__(wrapped)
        self.cache = cache or ReportCache()

    def generate(self, session: Session, params: Optional[Params] = None) -> ReportData:
        key = (self.code, tuple(sorted((k, str(v)) for k, v in (params or {}).items() if v not in (None, ""))))
        cached = self.cache.get(key)
        if cached is not None:
            # повертаємо копію, щоб наступні декоратори не змінювали закешований об'єкт
            return replace(cached, summary={**cached.summary, "Джерело даних": "кеш"})
        result = super().generate(session, params)
        self.cache.put(key, result)
        return replace(result, summary={**result.summary, "Джерело даних": "БД"})


class TimedReport(ReportDecorator):
    def generate(self, session: Session, params: Optional[Params] = None) -> ReportData:
        started = time.perf_counter()
        result = super().generate(session, params)
        result.summary["Час формування, мс"] = round((time.perf_counter() - started) * 1000, 2)
        return result


class ReportCacheInvalidator(EventListener):
    """Observer: при будь-якій зміні даних скидає кеш звітів."""

    def handle(self, event: DomainEvent) -> None:
        ReportCache().clear()
