from __future__ import annotations

from app.core.security import hash_password, verify_password


def test_password_hashing_is_salted_and_verifiable():
    first = hash_password("secret-password")
    second = hash_password("secret-password")
    assert first != second
    assert "secret-password" not in first
    assert verify_password("secret-password", first)
    assert not verify_password("wrong-password", first)


def test_register_login_me_and_logout(client):
    email = "auth_flow@example.com"
    register = client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "display_name": "Auth Flow"},
    )
    assert register.status_code == 201, register.text
    token = register.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == email

    duplicate = client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "display_name": "Again"},
    )
    assert duplicate.status_code == 409

    bad_login = client.post(
        "/api/auth/login", json={"email": email, "password": "wrong-password"}
    )
    assert bad_login.status_code == 401

    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    assert login.status_code == 200
    new_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200

    logout = client.post("/api/auth/logout", headers=new_headers)
    assert logout.status_code == 200
    assert client.get("/api/auth/me", headers=new_headers).status_code == 401


def test_unauthorized_requests_are_rejected(client):
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/graph").status_code == 401
    assert client.post("/api/assistant/chat", json={"message": "hello"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_invalid_registration_payload(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "not-an-email", "password": "short", "display_name": ""},
    )
    assert response.status_code == 422


def test_change_password_revokes_other_sessions(client):
    email = "password_change@example.com"
    first = client.post(
        "/api/auth/register",
        json={"email": email, "password": "old-password-1", "display_name": "PW"},
    )
    assert first.status_code == 201
    first_headers = {"Authorization": f"Bearer {first.json()['access_token']}"}
    second = client.post(
        "/api/auth/login", json={"email": email, "password": "old-password-1"}
    )
    second_headers = {"Authorization": f"Bearer {second.json()['access_token']}"}

    changed = client.post(
        "/api/auth/change-password",
        params={"current_password": "old-password-1", "new_password": "new-password-2"},
        headers=second_headers,
    )
    assert changed.status_code == 200, changed.text
    assert client.get("/api/auth/me", headers=first_headers).status_code == 401
    assert client.get("/api/auth/me", headers=second_headers).status_code == 200

    relogin = client.post("/api/auth/login", json={"email": email, "password": "new-password-2"})
    assert relogin.status_code == 200
