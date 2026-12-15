"""GoF Singleton — потокобезпечний метаклас.

Будь-який клас, що використовує ``SingletonMeta``, матиме рівно один екземпляр
на процес. Використовується для конфігурації (`AppConfig`), підключення до БД
(`Database`) та шини подій (`EventBus`).
"""
import threading


class SingletonMeta(type):
    _instances: dict = {}
    _lock = threading.RLock()  # RLock: синглтон може створювати інший синглтон у __init__

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            with cls._lock:
                # подвійна перевірка: інший потік міг створити екземпляр, поки ми чекали lock
                if cls not in cls._instances:
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]

    @classmethod
    def reset(mcs, cls) -> None:
        """Скидає екземпляр (використовується лише в тестах)."""
        with mcs._lock:
            mcs._instances.pop(cls, None)
