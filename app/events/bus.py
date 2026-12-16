"""Шина доменних подій — GoF Observer (Publisher/Subscriber).

``EventBus`` (Subject, Singleton) зберігає підписників для кожного типу
події. Сервіси лише публікують факт («виставлено оцінку»), не знаючи, хто і
як на нього реагує: облік боргів, перерахунок середнього балу, сповіщення,
скидання кешу звітів. Це зменшує зв'язаність (GRASP Low Coupling,
Indirection) і дозволяє додавати нові реакції без зміни сервісу оцінок (OCP).
"""
from abc import ABC, abstractmethod
from collections import defaultdict
from typing import DefaultDict, List, Type

from app.core.singleton import SingletonMeta


class DomainEvent:
    """Базовий клас подій."""


class EventListener(ABC):
    """Observer."""

    @abstractmethod
    def handle(self, event: DomainEvent) -> None:
        ...


class EventBus(metaclass=SingletonMeta):
    def __init__(self) -> None:
        self._listeners: DefaultDict[Type[DomainEvent], List[EventListener]] = defaultdict(list)

    def subscribe(self, event_type: Type[DomainEvent], listener: EventListener) -> None:
        if listener not in self._listeners[event_type]:
            self._listeners[event_type].append(listener)

    def unsubscribe(self, event_type: Type[DomainEvent], listener: EventListener) -> None:
        if listener in self._listeners[event_type]:
            self._listeners[event_type].remove(listener)

    def publish(self, event: DomainEvent) -> None:
        for listener in list(self._listeners[type(event)]):
            listener.handle(event)

    def listeners(self, event_type: Type[DomainEvent]) -> List[EventListener]:
        return list(self._listeners[event_type])

    def clear(self) -> None:
        self._listeners.clear()
