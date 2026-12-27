import uuid


def unique_email():
    return f"{uuid.uuid4().hex}@example.com"


def register_and_login(client, role=None):
    email = unique_email()
    password = "TestPassword123!"
    username = f"user-{uuid.uuid4().hex[:8]}"

    registration = client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email,
            "password": password,
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert login.status_code == 200
    return login.json(), registration.json(), email, password


def test_register_login_and_me(client):
    tokens, registered, _, _ = register_and_login(client)
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert registered["role"] == "viewer"

    profile = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["email"] == registered["email"]


def test_invalid_credentials(client):
    email = unique_email()
    response = client.post(
        "/auth/login",
        data={"username": email, "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_incorrect_password_for_registered_user(client):
    tokens, _, email, _ = register_and_login(client)
    assert tokens["access_token"]
    response = client.post(
        "/auth/login",
        data={"username": email, "password": "WrongPassword123!"},
    )
    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


def test_unregistered_email(client):
    response = client.post(
        "/auth/login",
        data={
            "username": "not-registered@example.com",
            "password": "WrongPassword123!",
        },
    )
    assert response.status_code == 401


def test_refresh_rotation_reuse_and_logout(client):
    tokens, _, _, _ = register_and_login(client)
    refresh = client.post(
        "/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh.status_code == 200
    assert refresh.json()["access_token"]
    assert refresh.json()["refresh_token"] != tokens["refresh_token"]

    reused = client.post(
        "/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reused.status_code == 401

    logout = client.post(
        "/auth/logout",
        json={"refresh_token": refresh.json()["refresh_token"]},
        headers={
            "Authorization": f"Bearer {refresh.json()['access_token']}",
        },
    )
    assert logout.status_code == 200

    reused_after_logout = client.post(
        "/auth/refresh",
        json={"refresh_token": refresh.json()["refresh_token"]},
    )
    assert reused_after_logout.status_code == 401


def test_unauthorized_api_access(client):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_login_normalizes_email_case(client):
    email = unique_email()
    password = "TestPassword123!"
    username = f"user-{uuid.uuid4().hex[:8]}"
    registration = client.post(
        "/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    assert registration.status_code == 201

    login = client.post(
        "/auth/login",
        data={
            "username": f"  {email.upper()}  ",
            "password": password,
        },
    )
    assert login.status_code == 200
