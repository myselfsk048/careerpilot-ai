"""Test configuration. Runs on SQLite by default; set TEST_DATABASE_URL to a PostgreSQL URL (with the pgvector
extension available) to run the same suite against pgvector."""
import os

os.environ["ENV"] = "test"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["LLM_PROVIDER"] = "none"
os.environ["EMBEDDING_PROVIDER"] = "local"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import Base, engine
from app.main import app
from app.security import limiter

from .data import RESUME_BACKEND, SAMPLE_JOBS


@pytest.fixture(autouse=True)
def fresh_db():
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(client: TestClient, email="ana@example.com", password="correct-horse-1", name="Ana Rao"):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": password, "full_name": name})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def user(client):
    return register(client)


@pytest.fixture
def seeded(client, user):
    """Logged-in client with a backend resume and sample jobs."""
    r = client.post("/api/v1/resumes/text", json={"text": RESUME_BACKEND, "name": "ana.txt"})
    assert r.status_code == 201, r.text
    for j in SAMPLE_JOBS:
        assert client.post("/api/v1/jobs", json=j).status_code == 201
    return client
