"""Базовий звіт — GoF Template Method.

``Report.generate()`` — шаблонний метод, що задає незмінний алгоритм
побудови будь-якого звіту:

    1. collect()     — вибрати дані з БД          (абстрактний крок)
    2. build_rows()  — згрупувати й обчислити     (абстрактний крок)
    3. sort_rows()   — впорядкувати рядки         (hook, можна перевизначити)
    4. summarize()   — підсумок звіту             (hook)
    5. упакувати результат у ReportData

Конкретні звіти перевизначають лише кроки, що відрізняються.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

Params = Dict[str, Optional[str]]


@dataclass
class ReportData:
    code: str
    title: str
    columns: List[Dict[str, str]]
    rows: List[Dict[str, Any]]
    summary: Dict[str, Any] = field(default_factory=dict)
    params: Params = field(default_factory=dict)
    generated_at: datetime = field(default_factory=datetime.now)


class Report(ABC):
    code: str = ""
    title: str = ""
    columns: Tuple[Tuple[str, str], ...] = ()

    def generate(self, session: Session, params: Optional[Params] = None) -> ReportData:
        """Шаблонний метод."""
        params = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        raw = self.collect(session, params)
        rows = self.build_rows(raw, params)
        rows = self.sort_rows(rows)
        return ReportData(code=self.code, title=self.title,
                          columns=[{"key": k, "title": t} for k, t in self.columns],
                          rows=rows, summary=self.summarize(rows, raw), params=params)

    @abstractmethod
    def collect(self, session: Session, params: Params) -> Any:
        ...

    @abstractmethod
    def build_rows(self, raw: Any, params: Params) -> List[Dict[str, Any]]:
        ...

    def sort_rows(self, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return rows

    def summarize(self, rows: List[Dict[str, Any]], raw: Any) -> Dict[str, Any]:
        return {"Кількість рядків": len(rows)}
