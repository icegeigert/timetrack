import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from timetrack import db, seed  # noqa: E402
from timetrack.web import create_app  # noqa: E402

NOW = datetime(2025, 3, 12, 9, 0, 0)


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "test.db"
    db.init_db(path)
    return path


@pytest.fixture
def con(db_path):
    connection = db.connect(db_path)
    seed.seed(connection, today=NOW.date(), demo_shifts=False)
    try:
        yield connection
    finally:
        connection.close()


@pytest.fixture
def clock():
    state = {"now": NOW}
    return state


@pytest.fixture
def app(db_path, clock):
    application = create_app(str(db_path), secret_key="test-secret", clock=lambda: clock["now"])
    application.config.update(TESTING=True)
    con = db.connect(db_path)
    seed.seed(con, today=clock["now"].date(), demo_shifts=False)
    con.close()
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, login_name="smirnov", password="employee123"):
    return client.post(
        "/login",
        data={"login": login_name, "password": password},
        follow_redirects=True,
    )
