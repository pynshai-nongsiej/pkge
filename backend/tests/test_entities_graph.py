from __future__ import annotations

from tests.conftest import entity_by_name


def test_entity_crud_and_manual_relationship(client, auth, sample_document):
    python = entity_by_name(client, auth, "Python")
    guido = entity_by_name(client, auth, "Guido van Rossum")
    assert python["type"] in {"ProgrammingLanguage", "Technology"}
    assert guido["type"] == "Person"

    detail = client.get(f"/api/entities/{python['id']}", headers=auth)
    assert detail.status_code == 200
    assert detail.json()["mentions"]
    assert detail.json()["documents"]

    created = client.post(
        "/api/entities",
        json={"name": "Ada Lovelace", "type": "Person", "description": "Mathematician"},
        headers=auth,
    )
    assert created.status_code == 201, created.text
    ada = created.json()
    duplicate = client.post(
        "/api/entities",
        json={"name": "ada lovelace", "type": "Person"},
        headers=auth,
    )
    assert duplicate.status_code == 409

    relationship = client.post(
        "/api/graph/relationships",
        json={
            "source_id": python["id"],
            "target_id": ada["id"],
            "type": "KNOWS",
            "evidence": "Manual link added in test",
            "confidence": 0.9,
        },
        headers=auth,
    )
    assert relationship.status_code == 201, relationship.text
    rel_id = relationship.json()["relationship"]["id"]

    neighbors = client.get(f"/api/graph/neighbors/{ada['id']}", headers=auth)
    assert neighbors.status_code == 200
    assert any(node["id"] == python["id"] for node in neighbors.json()["nodes"])

    path = client.get(
        "/api/graph/path",
        params={"source": guido["id"], "target": ada["id"], "max_depth": 4},
        headers=auth,
    )
    assert path.status_code == 200, path.text
    assert path.json()["length"] >= 2

    edge = client.get(f"/api/graph/relationships/{rel_id}", headers=auth)
    assert edge.status_code == 200
    assert edge.json()["edge"]["evidence"] == "Manual link added in test"

    updated = client.put(
        f"/api/graph/relationships/{rel_id}",
        json={"confidence": 0.95, "type": "RELATED_TO"},
        headers=auth,
    )
    assert updated.status_code == 200
    assert updated.json()["relationship"]["type"] == "RELATED_TO"

    deleted = client.delete(f"/api/graph/relationships/{rel_id}", headers=auth)
    assert deleted.status_code == 204
    assert client.get(f"/api/graph/relationships/{rel_id}", headers=auth).status_code == 404


def test_entity_update_and_merge(client, auth, sample_document):
    guido = entity_by_name(client, auth, "Guido van Rossum")
    alias_entity = client.post(
        "/api/entities",
        json={"name": "G. van Rossum", "type": "Person", "description": "Alias candidate"},
        headers=auth,
    )
    assert alias_entity.status_code == 201

    merged = client.post(
        "/api/entities/merge",
        json={"source_id": alias_entity.json()["id"], "target_id": guido["id"]},
        headers=auth,
    )
    assert merged.status_code == 200, merged.text
    assert merged.json()["id"] == guido["id"]
    assert client.get(f"/api/entities/{alias_entity.json()['id']}", headers=auth).status_code == 404

    updated = client.put(
        f"/api/entities/{guido['id']}",
        json={"description": "Creator of Python", "aliases": ["gvr"]},
        headers=auth,
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Creator of Python"
    assert "gvr" in updated.json()["aliases"]

    duplicates = client.get("/api/entities/duplicates", headers=auth)
    assert duplicates.status_code == 200
    assert isinstance(duplicates.json(), list)


def test_entity_delete_removes_graph_node(client, auth, sample_document):
    created = client.post(
        "/api/entities",
        json={"name": "Temporary Entity", "type": "Concept"},
        headers=auth,
    )
    entity_id = created.json()["id"]
    assert client.delete(f"/api/entities/{entity_id}", headers=auth).status_code == 204
    assert client.get(f"/api/graph/node/{entity_id}", headers=auth).status_code == 404


def test_graph_filters_search_and_stats(client, auth, sample_document):
    graph = client.get("/api/graph", params={"limit": 50, "types": "Person"}, headers=auth)
    assert graph.status_code == 200
    assert graph.json()["nodes"]
    assert all(node["type"] == "Person" for node in graph.json()["nodes"])

    search = client.get("/api/graph", params={"q": "Python", "limit": 50}, headers=auth)
    assert search.status_code == 200
    assert any("Python" in node["name"] for node in search.json()["nodes"])

    stats = client.get("/api/graph/stats", headers=auth)
    assert stats.status_code == 200
    assert stats.json()["nodes"] > 0
    assert stats.json()["edges"] > 0


def test_cross_user_entity_access_is_denied(client, auth, second_auth, sample_document):
    python = entity_by_name(client, auth, "Python")
    assert client.get(f"/api/entities/{python['id']}", headers=second_auth).status_code == 404
    assert client.get(f"/api/graph/node/{python['id']}", headers=second_auth).status_code == 404
