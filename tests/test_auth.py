from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from src.app import app


client = TestClient(app)


def test_login_with_wrong_password():
    response = client.post(
        "/login",
        data={
            "username": "user_a",
            "password": "wrong-password",
        },
    )

    assert response.status_code == 401
    assert response.json()["code"] == "HTTP_401"


def test_auth_me_without_token():
    response = client.get("/auth/me")

    assert response.status_code == 401
    assert response.json()["code"] == "HTTP_401"


def test_auth_me_with_expired_token(monkeypatch):
    # 只在这个测试中注入测试密钥，不使用真实密钥
    test_secret = "test-only-secret-key-with-at-least-32-bytes"
    monkeypatch.setenv("JWT_SECRET", test_secret)

    expired_token = jwt.encode(
        {
            "sub": "user_a",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        test_secret,
        algorithm="HS256",
    )

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "HTTP_401"

def test_login_success(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-only-secret-key-with-at-least-32-bytes")
    response = client.post(
        "/login",
        data={
            "username": "user_a",
            "password": "LocalTestA-2026",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
