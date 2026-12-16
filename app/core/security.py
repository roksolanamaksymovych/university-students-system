"""Хешування паролів та підписані токени доступу (без зовнішніх залежностей).

Пароль: PBKDF2-HMAC-SHA256 із сіллю. Токен: base64(payload).HMAC-підпис —
спрощений аналог JWT з полями ``sub`` (id користувача), ``role`` та ``exp``.
"""
import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional

from app.core.config import AppConfig

_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), _ITERATIONS)
    return hmac.compare_digest(digest.hex(), digest_hex)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _sign(payload: str) -> str:
    key = AppConfig().secret_key.encode()
    return _b64(hmac.new(key, payload.encode(), hashlib.sha256).digest())


def create_token(user_id: int, role: str) -> str:
    payload = _b64(json.dumps({"sub": user_id, "role": role,
                               "exp": int(time.time()) + AppConfig().token_ttl_seconds}).encode())
    return f"{payload}.{_sign(payload)}"


def decode_token(token: str) -> Optional[dict]:
    try:
        payload, signature = token.split(".")
    except ValueError:
        return None
    if not hmac.compare_digest(signature, _sign(payload)):
        return None
    data = json.loads(_unb64(payload))
    if data.get("exp", 0) < time.time():
        return None
    return data
