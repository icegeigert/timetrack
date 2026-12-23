"""Аутентификация и роли: хеширование паролей и вход по логину."""

from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3

from . import db
from .timecalc import Forbidden

ITERATIONS = 120_000
ROLE_TITLES = {"employee": "Сотрудник", "manager": "Руководитель"}


def hash_password(password: str, salt: bytes | None = None, iterations: int = ITERATIONS) -> str:
    """Формат хранения: pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>."""
    if not password or len(password) < 6:
        raise ValueError("Пароль должен содержать не менее 6 символов")
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_hex, hash_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


def authenticate(con: sqlite3.Connection, login: str, password: str) -> sqlite3.Row | None:
    """Возвращает пользователя при верных логине и пароле, иначе None."""
    user = db.get_user_by_login(con, (login or "").strip().lower())
    if user is None or not user["is_active"]:
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return user


def ensure_manager_department(manager: sqlite3.Row, department_id: int | None) -> int:
    """Руководитель может смотреть только свой отдел: чужой отдел запрещён."""
    own = int(manager["department_id"])
    if department_id is None or int(department_id) == own:
        return own
    raise Forbidden("Руководитель может просматривать только свой отдел")
