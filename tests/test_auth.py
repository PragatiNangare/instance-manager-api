import jwt

from app.security import ALGORITHM, SECRET_KEY, create_access_token


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_success_and_hides_password(client):
    r = client.post("/auth/register", json={"email": "A@Example.com", "password": "password123"})
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "a@example.com"  # normalized
    assert body["role"] == "user"
    assert "password" not in body and "hashed_password" not in body


def test_register_duplicate_email(client):
    payload = {"email": "dup@example.com", "password": "password123"}
    assert client.post("/auth/register", json=payload).status_code == 201
    assert client.post("/auth/register", json=payload).status_code == 409


def test_register_validation(client):
    assert client.post("/auth/register", json={"email": "nope", "password": "password123"}).status_code == 422
    assert client.post("/auth/register", json={"email": "a@b.com", "password": "short"}).status_code == 422


def test_login_success_and_me(client):
    client.post("/auth/register", json={"email": "u@example.com", "password": "password123"})
    r = client.post("/auth/login", data={"username": "u@example.com", "password": "password123"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["email"] == "u@example.com"


def test_login_wrong_password(client):
    client.post("/auth/register", json={"email": "u@example.com", "password": "password123"})
    r = client.post("/auth/login", data={"username": "u@example.com", "password": "wrong-pass"})
    assert r.status_code == 401


def test_login_unknown_user(client):
    r = client.post("/auth/login", data={"username": "ghost@example.com", "password": "password123"})
    assert r.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/instances").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_expired_token_rejected(client):
    client.post("/auth/register", json={"email": "u@example.com", "password": "password123"})
    expired = jwt.encode({"sub": "1", "role": "user", "exp": 1}, SECRET_KEY, algorithm=ALGORITHM)
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401


def test_token_for_deleted_user_rejected(client):
    token = create_access_token(user_id=9999, role="user")
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_admin_role_only_for_configured_email(client, admin_headers, auth_headers):
    assert client.get("/auth/me", headers=admin_headers).json()["role"] == "admin"
    assert client.get("/auth/me", headers=auth_headers).json()["role"] == "user"
