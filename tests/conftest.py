import os

os.environ["DATABASE_URL"] = "sqlite:///./test_university.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import seed  # noqa: E402
from app.core.database import Database  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    seed.run()
    yield
    Database().engine.dispose()
    if os.path.exists("test_university.db"):
        os.remove("test_university.db")


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def _login(client, username, password):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="session")
def admin(client):
    return _login(client, "admin", "admin123")


@pytest.fixture(scope="session")
def teacher(client):
    return _login(client, "petrenko", "teacher123")


@pytest.fixture(scope="session")
def student(client):
    return _login(client, "pz230301", "student123")


@pytest.fixture
def session():
    s = Database().session()
    yield s
    s.rollback()
    s.close()
