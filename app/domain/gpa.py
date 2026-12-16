"""Розрахунок середнього балу — GoF Strategy.

Адміністратор у налаштуваннях обирає метод розрахунку, а ``GpaCalculator``
(контекст) делегує обчислення обраній стратегії. Нова стратегія додається
реєстрацією у ``GPA_STRATEGIES`` без зміни коду, що її використовує.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional


@dataclass(frozen=True)
class ScoredSubject:
    score: int
    credits: float


class GpaStrategy(ABC):
    code: str = ""
    title: str = ""

    @abstractmethod
    def calculate(self, items: List[ScoredSubject]) -> Optional[float]:
        ...


class ArithmeticMeanStrategy(GpaStrategy):
    code = "arithmetic"
    title = "Середнє арифметичне"

    def calculate(self, items: List[ScoredSubject]) -> Optional[float]:
        if not items:
            return None
        return round(sum(i.score for i in items) / len(items), 2)


class CreditWeightedStrategy(GpaStrategy):
    code = "weighted"
    title = "Середнє, зважене на кредити ЄКТС"

    def calculate(self, items: List[ScoredSubject]) -> Optional[float]:
        total_credits = sum(i.credits for i in items)
        if not items or total_credits == 0:
            return None
        return round(sum(i.score * i.credits for i in items) / total_credits, 2)


GPA_STRATEGIES: Dict[str, GpaStrategy] = {
    s.code: s for s in (ArithmeticMeanStrategy(), CreditWeightedStrategy())
}


class GpaCalculator:
    """Context стратегії."""

    def __init__(self, strategy: GpaStrategy) -> None:
        self._strategy = strategy

    @classmethod
    def by_code(cls, code: str) -> "GpaCalculator":
        return cls(GPA_STRATEGIES.get(code, GPA_STRATEGIES["arithmetic"]))

    @property
    def strategy(self) -> GpaStrategy:
        return self._strategy

    def calculate(self, items: Iterable[ScoredSubject]) -> Optional[float]:
        return self._strategy.calculate(list(items))
