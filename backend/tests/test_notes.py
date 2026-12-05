from __future__ import annotations


def test_note_creation_extraction_tags_and_links(client, auth):
    beta = client.post(
        "/api/notes",
        json={"title": "Beta Note", "content_md": "Neo4j is a graph database.", "tags": ["graphs"]},
        headers=auth,
    )
    assert beta.status_code == 201, beta.text
    beta_id = beta.json()["id"]

    alpha = client.post(
        "/api/notes",
        json={
            "title": "Alpha Note",
            "content_md": (
                "# Alpha\n\nPython is a programming language. "
                "Guido van Rossum created Python. See [[Beta Note]] for graph details."
            ),
            "category": "research",
            "tags": ["Python", "ai"],
        },
        headers=auth,
    )
    assert alpha.status_code == 201, alpha.text
    body = alpha.json()
    assert set(body["tags"]) == {"python", "ai"}
    assert body["category"] == "research"
    assert any(link["target_note_id"] == beta_id for link in body["links"])

    beta_detail = client.get(f"/api/notes/{beta_id}", headers=auth).json()
    assert any(backlink["note_id"] == body["id"] for backlink in beta_detail["backlinks"])

    entity_search = client.get("/api/search", params={"q": "Python", "mode": "keyword"}, headers=auth)
    assert any(result["kind"] == "note" and result["id"] == body["id"] for result in entity_search.json()["results"])


def test_note_update_revision_and_restore(client, auth):
    created = client.post(
        "/api/notes",
        json={"title": "Versioned", "content_md": "Version one content."},
        headers=auth,
    )
    assert created.status_code == 201
    note_id = created.json()["id"]

    updated = client.put(
        f"/api/notes/{note_id}",
        json={"content_md": "Version two content about FastAPI."},
        headers=auth,
    )
    assert updated.status_code == 200
    assert "Version two" in updated.json()["content_md"]

    revisions = client.get(f"/api/notes/{note_id}/revisions", headers=auth)
    assert revisions.status_code == 200
    assert len(revisions.json()) >= 1
    revision_id = revisions.json()[0]["id"]
    assert "Version one" in revisions.json()[0]["content_md"]

    restored = client.post(
        f"/api/notes/{note_id}/revisions/{revision_id}/restore", headers=auth
    )
    assert restored.status_code == 200, restored.text
    assert "Version one" in restored.json()["content_md"]


def test_note_filters_and_isolation(client, auth, second_auth):
    created = client.post(
        "/api/notes",
        json={"title": "Filtered Note", "content_md": "Content", "tags": ["filtertag"], "pinned": True},
        headers=auth,
    )
    assert created.status_code == 201
    note_id = created.json()["id"]

    listing = client.get("/api/notes", params={"tag": "filtertag"}, headers=auth)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    pinned = client.get("/api/notes", params={"pinned": "true"}, headers=auth)
    assert any(item["id"] == note_id for item in pinned.json()["items"])

    assert client.get(f"/api/notes/{note_id}", headers=second_auth).status_code == 404
    assert client.put(
        f"/api/notes/{note_id}", json={"title": "Hijacked"}, headers=second_auth
    ).status_code == 404


def test_note_delete(client, auth):
    created = client.post(
        "/api/notes",
        json={"title": "Delete Me", "content_md": "Temporary note about Redis."},
        headers=auth,
    )
    note_id = created.json()["id"]
    deleted = client.delete(f"/api/notes/{note_id}", headers=auth)
    assert deleted.status_code == 204
    assert client.get(f"/api/notes/{note_id}", headers=auth).status_code == 404
