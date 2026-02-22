def test_register_returns_201(e2e_client):
    resp = e2e_client.post("/auth/register", json={"email": "alice@example.com", "password": "secret"})
    assert resp.status_code == 201
    assert resp.json()["detail"] == "registered"


def test_register_duplicate_returns_409(e2e_client):
    e2e_client.post("/auth/register", json={"email": "bob@example.com", "password": "pass"})
    resp = e2e_client.post("/auth/register", json={"email": "bob@example.com", "password": "pass"})
    assert resp.status_code == 409


def test_login_returns_token(e2e_client):
    e2e_client.post("/auth/register", json={"email": "carol@example.com", "password": "mypass"})
    resp = e2e_client.post("/auth/login", json={"email": "carol@example.com", "password": "mypass"})
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"


def test_login_wrong_password_returns_401(e2e_client):
    e2e_client.post("/auth/register", json={"email": "dave@example.com", "password": "correct"})
    resp = e2e_client.post("/auth/login", json={"email": "dave@example.com", "password": "wrong"})
    assert resp.status_code == 401


def test_login_unknown_user_returns_401(e2e_client):
    resp = e2e_client.post("/auth/login", json={"email": "nobody@example.com", "password": "x"})
    assert resp.status_code == 401
