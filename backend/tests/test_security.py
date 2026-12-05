from __future__ import annotations

import pytest

from app.ingestion.url_fetch import UrlImportError, validate_public_url


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://localhost:8000/",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://user:pass@example.com/",
        "http://example.com:8080/",
    ],
)
def test_ssrf_validation_blocks_dangerous_urls(url):
    with pytest.raises(UrlImportError):
        validate_public_url(url)


def test_unsupported_relationship_type_is_rejected(client, auth, sample_document):
    from tests.conftest import entity_by_name

    python = entity_by_name(client, auth, "Python")
    guido = entity_by_name(client, auth, "Guido van Rossum")
    response = client.post(
        "/api/graph/relationships",
        json={
            "source_id": python["id"],
            "target_id": guido["id"],
            "type": "DEFINITELY_NOT_A_RELATIONSHIP",
        },
        headers=auth,
    )
    assert response.status_code == 422


def test_cannot_create_self_relationship(client, auth, sample_document):
    from tests.conftest import entity_by_name

    python = entity_by_name(client, auth, "Python")
    response = client.post(
        "/api/graph/relationships",
        json={"source_id": python["id"], "target_id": python["id"], "type": "RELATED_TO"},
        headers=auth,
    )
    assert response.status_code == 422


def test_system_source_nodes_cannot_be_deleted_as_entities(client, auth, sample_document):
    entities = client.get(
        "/api/entities", params={"include_system": "true", "limit": 100}, headers=auth
    ).json()["items"]
    document_node = next(entity for entity in entities if entity["type"] == "Document")
    assert client.delete(f"/api/entities/{document_node['id']}", headers=auth).status_code == 400
    assert client.put(
        f"/api/entities/{document_node['id']}", json={"name": "Hacked"}, headers=auth
    ).status_code == 400


def test_security_headers_and_health(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] is True
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
