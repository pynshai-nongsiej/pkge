from __future__ import annotations


def test_discovery_analysis_and_acceptance(client, auth, sample_document):
    analyzed = client.post("/api/discoveries/analyze", headers=auth)
    assert analyzed.status_code == 200, analyzed.text
    analysis = analyzed.json()
    assert analysis["created"] > 0
    assert isinstance(analysis["by_kind"], dict)
    assert analysis["took_ms"] >= 0

    listing = client.get("/api/discoveries", params={"status": "new", "limit": 100}, headers=auth)
    assert listing.status_code == 200
    items = listing.json()["items"]
    assert items
    assert {item["status"] for item in items} == {"new"}

    linkable = next(
        (
            item
            for item in items
            if item["kind"] in {"suggested_connection", "missing_relationship"}
        ),
        None,
    )
    if linkable:
        accepted = client.post(f"/api/discoveries/{linkable['id']}/accept", headers=auth)
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["relationship_id"]
        assert accepted.json()["discovery"]["status"] == "accepted"
        edge = client.get(
            f"/api/graph/relationships/{accepted.json()['relationship_id']}", headers=auth
        )
        assert edge.status_code == 200
        assert edge.json()["edge"]["origin"] == "user_verified"
    else:
        accepted = client.post(f"/api/discoveries/{items[0]['id']}/accept", headers=auth)
        assert accepted.status_code == 200

    remaining = client.get("/api/discoveries", params={"status": "new"}, headers=auth)
    if remaining.json()["items"]:
        dismissed = client.post(
            f"/api/discoveries/{remaining.json()['items'][0]['id']}/dismiss", headers=auth
        )
        assert dismissed.status_code == 200
        assert dismissed.json()["discovery"]["status"] == "dismissed"


def test_timeline_and_dashboard(client, auth, sample_document):
    timeline = client.get("/api/timeline", params={"limit": 100}, headers=auth)
    assert timeline.status_code == 200
    events = timeline.json()["items"]
    assert any(event["event_type"] == "document.processed" for event in events)
    assert any(event["event_type"] == "document.added" for event in events)

    filtered = client.get(
        "/api/timeline", params={"event_type": "document.processed"}, headers=auth
    )
    assert filtered.status_code == 200
    assert all(event["event_type"] == "document.processed" for event in filtered.json()["items"])

    dashboard = client.get("/api/dashboard", headers=auth)
    assert dashboard.status_code == 200
    body = dashboard.json()
    assert body["counts"]["documents"] >= 1
    assert body["counts"]["entities"] >= 1
    assert body["counts"]["relationships"] >= 1
    assert body["recent_activity"]
    assert body["top_entities"]
    assert len(body["growth"]) == 14
    assert body["system"]["llm_provider"] == "extractive"


def test_discovery_isolation(client, auth, second_auth):
    client.post("/api/discoveries/analyze", headers=auth)
    own = client.get("/api/discoveries", headers=auth).json()
    other = client.get("/api/discoveries", headers=second_auth).json()
    own_ids = {item["id"] for item in own["items"]}
    other_ids = {item["id"] for item in other["items"]}
    assert not (own_ids & other_ids)
    if own["items"]:
        assert client.get(
            f"/api/discoveries/{own['items'][0]['id']}", headers=second_auth
        ).status_code == 404
