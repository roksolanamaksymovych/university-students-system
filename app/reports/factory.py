"""Фабрика звітів: створює звіт за кодом і «загортає» його в декоратори."""
from typing import Dict, List, Type

from app.domain.errors import NotFound
from app.reports.base import Report
from app.reports.decorators import CachedReport, TimedReport
from app.reports.reports import (
    AcademicDebtReport, CoursePerformanceReport, GroupPerformanceReport, TeacherStatisticsReport,
)


class ReportFactory:
    _registry: Dict[str, Type[Report]] = {
        cls.code: cls for cls in (GroupPerformanceReport, CoursePerformanceReport,
                                  TeacherStatisticsReport, AcademicDebtReport)
    }

    @classmethod
    def create(cls, code: str, cached: bool = True) -> Report:
        try:
            report: Report = cls._registry[code]()
        except KeyError:
            raise NotFound(f"Звіт «{code}» не існує")
        if cached:
            report = CachedReport(report)
        return TimedReport(report)

    @classmethod
    def available(cls) -> List[Dict[str, str]]:
        return [{"code": code, "title": rc.title} for code, rc in cls._registry.items()]

    @classmethod
    def register(cls, report_cls: Type[Report]) -> None:
        cls._registry[report_cls.code] = report_cls
