"""Експорт звітів — GoF Adapter.

Клієнтський код (REST-контролер) працює з цільовим інтерфейсом
``ReportExporter.export(report) -> ExportedFile``. Стандартні бібліотеки мають
власні, несумісні інтерфейси: ``csv.writer`` пише списки у текстовий потік,
``json`` серіалізує словники. Адаптери перетворюють ``ReportData`` у формат
адаптованих об'єктів і повертають результат у єдиному вигляді.
"""
import csv
import io
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Type

from app.domain.errors import NotFound
from app.reports.base import ReportData


@dataclass
class ExportedFile:
    content: bytes
    media_type: str
    extension: str


class ReportExporter(ABC):
    """Target."""

    @abstractmethod
    def export(self, report: ReportData) -> ExportedFile:
        ...


class CsvExportAdapter(ReportExporter):
    """Адаптує csv.writer (Adaptee). UTF-8 з BOM і «;» — щоб Excel коректно відкривав кирилицю."""

    def export(self, report: ReportData) -> ExportedFile:
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";")
        writer.writerow([report.title])
        writer.writerow([c["title"] for c in report.columns])
        for row in report.rows:
            writer.writerow(["" if row.get(c["key"]) is None else row.get(c["key"]) for c in report.columns])
        writer.writerow([])
        for key, value in report.summary.items():
            writer.writerow([key, value])
        return ExportedFile(("﻿" + buffer.getvalue()).encode("utf-8"), "text/csv; charset=utf-8", "csv")


class JsonExportAdapter(ReportExporter):
    """Адаптує модуль json (Adaptee)."""

    def export(self, report: ReportData) -> ExportedFile:
        payload = {"title": report.title, "generated_at": report.generated_at.isoformat(),
                   "params": report.params, "columns": report.columns, "rows": report.rows,
                   "summary": report.summary}
        return ExportedFile(json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8"),
                            "application/json", "json")


_EXPORTERS: Dict[str, Type[ReportExporter]] = {"csv": CsvExportAdapter, "json": JsonExportAdapter}


def exporter_for(fmt: str) -> ReportExporter:
    try:
        return _EXPORTERS[fmt]()
    except KeyError:
        raise NotFound(f"Формат «{fmt}» не підтримується")
