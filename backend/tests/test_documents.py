from __future__ import annotations

import uuid


def test_upload_multiple_files_and_duplicate_detection(client, auth):
    unique = uuid.uuid4().hex[:8]
    content = (
        f"Neo4j is a graph database. Neo4j was created by Neo4j Inc. "
        f"FastAPI is a Python framework. Reference {unique}."
    )
    response = client.post(
        "/api/documents/upload",
        files=[
            ("files", ("graph-notes.txt", content.encode(), "text/plain")),
            ("files", ("second.md", b"# Second\n\nRedis is a cache.", "text/markdown")),
        ],
        headers=auth,
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert len(payload["documents"]) == 2
    assert not payload["errors"]
    first = payload["documents"][0]["document"]
    assert first["status"] == "ready"
    assert first["entity_count"] >= 2
    assert first["filename"] == "graph-notes.txt"

    duplicate = client.post(
        "/api/documents/upload",
        files=[("files", ("copy.txt", content.encode(), "text/plain"))],
        headers=auth,
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["documents"] == []
    assert duplicate.json()["errors"][0]["error"] == "Duplicate document"
    assert duplicate.json()["errors"][0]["existing_document_id"] == first["id"]


def test_upload_rejects_bad_extension_and_empty_file(client, auth):
    bad = client.post(
        "/api/documents/upload",
        files=[("files", ("payload.exe", b"MZ\x90", "application/octet-stream"))],
        headers=auth,
    )
    assert bad.status_code == 200
    assert bad.json()["documents"] == []
    assert "Unsupported" in bad.json()["errors"][0]["error"]

    empty = client.post(
        "/api/documents/upload",
        files=[("files", ("empty.txt", b"", "text/plain"))],
        headers=auth,
    )
    assert empty.status_code == 200
    assert empty.json()["documents"] == []


def test_paste_list_detail_and_delete(client, auth, sample_document):
    document_id = sample_document["id"]
    listing = client.get("/api/documents", headers=auth)
    assert listing.status_code == 200
    assert any(item["id"] == document_id for item in listing.json()["items"])

    detail = client.get(f"/api/documents/{document_id}", headers=auth)
    assert detail.status_code == 200
    body = detail.json()
    assert body["status"] == "ready"
    assert body["summary"]
    assert body["entities"]
    assert any(entity["name"] == "Python" for entity in body["entities"])
    assert body["relationships"]
    assert body["text_preview"]

    deleted = client.delete(f"/api/documents/{document_id}", headers=auth)
    assert deleted.status_code == 204
    assert client.get(f"/api/documents/{document_id}", headers=auth).status_code == 404


def test_paste_duplicate_returns_conflict(client, auth, sample_text):
    first = client.post(
        "/api/documents/paste",
        json={"title": "First copy", "text": sample_text},
        headers=auth,
    )
    assert first.status_code == 200
    second = client.post(
        "/api/documents/paste",
        json={"title": "Second copy", "text": sample_text},
        headers=auth,
    )
    assert second.status_code == 409
    assert second.json()["detail"]["document_id"] == first.json()["document"]["id"]


def test_url_import_with_mocked_fetch(client, auth, monkeypatch):
    import app.api.routes.documents as documents_module

    monkeypatch.setattr(
        documents_module,
        "fetch_url",
        lambda url: (
            url,
            "Imported Web Page",
            "Knowledge graphs connect entities. Neo4j is a graph database.",
        ),
    )
    response = client.post(
        "/api/documents/url",
        json={"url": "https://example.com/knowledge"},
        headers=auth,
    )
    assert response.status_code == 200, response.text
    document = response.json()["document"]
    assert document["title"] == "Imported Web Page"
    assert document["source_url"] == "https://example.com/knowledge"
    assert document["status"] == "ready"


def test_private_urls_are_blocked(client, auth):
    response = client.post(
        "/api/documents/url",
        json={"url": "http://127.0.0.1/internal"},
        headers=auth,
    )
    assert response.status_code == 400
    assert "blocked" in response.json()["detail"].lower() or "private" in response.json()["detail"].lower()


def test_document_isolation_between_users(client, auth, second_auth, sample_document):
    response = client.get(f"/api/documents/{sample_document['id']}", headers=second_auth)
    assert response.status_code == 404
    assert client.delete(f"/api/documents/{sample_document['id']}", headers=second_auth).status_code == 404


def test_jobs_are_tracked(client, auth, sample_document):
    response = client.get("/api/jobs", headers=auth)
    assert response.status_code == 200
    jobs = response.json()["items"]
    assert jobs
    ingest_job = next(job for job in jobs if job["type"] == "ingest_document")
    assert ingest_job["status"] == "completed"
    assert ingest_job["progress"] == 100
    detail = client.get(f"/api/jobs/{ingest_job['id']}", headers=auth)
    assert detail.status_code == 200
    assert detail.json()["result"]["entity_count"] >= 1
