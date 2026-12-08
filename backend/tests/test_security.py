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


def test_rate_limiter_cleanup_forgets_idle_clients():
    from collections import deque

    from starlette.applications import Starlette

    from app.core.rate_limit import WINDOW_SECONDS, RateLimitMiddleware

    middleware = RateLimitMiddleware(Starlette())
    now = 1_000.0
    middleware._buckets["evicted"] = deque([now - WINDOW_SECONDS - 1])
    middleware._buckets["active"] = deque([now - 1])
    middleware._cleanup(now)
    assert "evicted" not in middleware._buckets
    assert "active" in middleware._buckets


def test_url_fetch_connects_to_the_validated_address(monkeypatch):
    """The fetch must dial the checked IP, not resolve the hostname again."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from app.ingestion import url_fetch

    seen: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            seen["host"] = self.headers.get("Host", "")
            seen["path"] = self.path
            payload = b"hello from the pinned address"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):  # noqa: D401
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setattr(
            url_fetch, "_resolve_public_addresses", lambda host, port: ["127.0.0.1"]
        )
        monkeypatch.setattr(url_fetch, "_ALLOWED_PORTS", {80, 443, server.server_port})
        final_url, title, text = url_fetch.fetch_url(
            f"http://docs.example.test:{server.server_port}/notes/page.txt"
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    assert text == "hello from the pinned address"
    assert title == "page.txt"
    assert seen["path"] == "/notes/page.txt"
    assert seen["host"] == f"docs.example.test:{server.server_port}"
    assert final_url == f"http://docs.example.test:{server.server_port}/notes/page.txt"
