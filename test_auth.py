import pytest

from timetrack import auth, db
from timetrack.timecalc import Forbidden


def test_hash_and_verify_roundtrip():
    stored = auth.hash_password("secret123")
    assert stored.startswith("pbkdf2_sha256$")
    assert auth.verify_password("secret123", stored)
    assert not auth.verify_password("secret124", stored)


def test_hash_password_uses_unique_salt():
    assert auth.hash_password("secret123") != auth.hash_password("secret123")


def test_short_password_rejected():
    with pytest.raises(ValueError):
        auth.hash_password("123")


def test_verify_garbage_hash_returns_false():
    assert not auth.verify_password("secret123", "not-a-hash")


def test_authenticate_ok(con):
    user = auth.authenticate(con, "  SMIRNOV ", "employee123")
    assert user is not None
    assert user["role"] == "employee"


def test_authenticate_wrong_password(con):
    assert auth.authenticate(con, "smirnov", "wrong") is None
    assert auth.authenticate(con, "unknown", "employee123") is None


def test_manager_scope_own_department(con):
    manager = db.get_user_by_login(con, "kuznetsov")
    assert auth.ensure_manager_department(manager, None) == manager["department_id"]
    assert auth.ensure_manager_department(manager, manager["department_id"]) == manager["department_id"]
    with pytest.raises(Forbidden):
        auth.ensure_manager_department(manager, manager["department_id"] + 1)
