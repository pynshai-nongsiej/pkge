from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

import pytest

TEST_DB = Path(tempfile.gettempdir()) / f"pkge_test_{uuid.uuid4().hex}.db"

os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{TEST_DB}",
        "SYNC_PROCESSING": "true",
        "SECRET_KEY": "test-secret-key-not-for-production",
        "RATE_LIMIT_ENABLED": "false",
        "EMBEDDING_PROVIDER": "hash",
        "LLM_PROVIDER": "none",
        "STORAGE_DIR": str(Path(tempfile.gettempdir()) / f"pkge_uploads_{uuid.uuid4().hex}"),
        "LOG_LEVEL": "WARNING",
    }
)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
    for suffix in ("", "-wal", "-shm"):
        Path(str(TEST_DB) + suffix).unlink(missing_ok=True)


def _register(client: TestClient) -> dict[str, str]:
    email = f"user_{uuid.uuid4().hex[:12]}@example.com"
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "correct-horse-battery", "display_name": "Test User"},
    )
    assert response.status_code == 201, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}", "X-Test-Email": email}


@pytest.fixture
def auth(client: TestClient) -> dict[str, str]:
    return _register(client)


@pytest.fixture
def second_auth(client: TestClient) -> dict[str, str]:
    return _register(client)


@pytest.fixture
def sample_text() -> str:
    return (
        "Python was created by Guido van Rossum. Guido van Rossum works at the Python "
        "Software Foundation. Django is a web framework that uses Python. FastAPI is a "
        "modern Python framework. Machine learning is a branch of artificial intelligence. "
        "Knowledge graphs connect entities and relationships."
    )


@pytest.fixture
def sample_document(client: TestClient, auth: dict[str, str], sample_text: str) -> dict:
    response = client.post(
        "/api/documents/paste",
        json={"title": "Programming Notes", "text": sample_text},
        headers=auth,
    )
    assert response.status_code == 200, response.text
    return response.json()["document"]


def entity_by_name(client: TestClient, auth: dict[str, str], name: str) -> dict:
    response = client.get("/api/entities", params={"q": name, "limit": 100}, headers=auth)
    assert response.status_code == 200, response.text
    for entity in response.json()["items"]:
        if entity["name"].lower() == name.lower():
            return entity
    raise AssertionError(f"Entity {name} not found: {response.json()['items']}")
