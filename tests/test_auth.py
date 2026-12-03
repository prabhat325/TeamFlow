"""Integration tests for Google OAuth 2.0 and workspace session authentication."""

import pytest
from authlib.integrations.starlette_client import OAuthError
from fastapi.responses import RedirectResponse
from fastapi.testclient import TestClient

import src.api.routers.auth as auth_router
from src.api.main import app
from src.db import TeamFlowDB, set_db


@pytest.fixture(autouse=True)
def _isolated_auth_db(tmp_path):
    set_db(TeamFlowDB(db_path=tmp_path / "test_auth.db"))
    yield
    set_db(None)


def test_auth_status_and_me_unauthenticated():
    client = TestClient(app)
    res = client.get("/auth/status")
    assert res.status_code == 200
    body = res.json()
    assert "google_oauth_configured" in body
    assert body["authenticated"] is False
    assert body["user"] is None

    me_res = client.get("/auth/me")
    assert me_res.status_code == 401


def test_email_signup_login_and_logout():
    client = TestClient(app)

    # Demo pre-seeded account works out of the box
    login_res = client.post(
        "/auth/login",
        json={"email": "architect@teamflow.dev", "password": "demo-password-2026"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["email"] == "architect@teamflow.dev"

    me_res = client.get("/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["user"]["provider"] == "email"

    logout_res = client.post("/auth/logout")
    assert logout_res.status_code == 200
    assert client.get("/auth/me").status_code == 401

    # Invalid password rejected
    bad_res = client.post(
        "/auth/login",
        json={"email": "architect@teamflow.dev", "password": "wrong-password"},
    )
    assert bad_res.status_code == 401

    # New signup creates session
    signup_res = client.post(
        "/auth/signup",
        json={"email": "ops@acme.io", "password": "secure-password-1", "name": "Acme Ops"},
    )
    assert signup_res.status_code == 201
    assert signup_res.json()["user"]["name"] == "Acme Ops"
    assert client.get("/auth/me").json()["user"]["email"] == "ops@acme.io"


def test_google_login_requires_config(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(auth_router, "is_google_oauth_configured", lambda: False)
    res = client.get("/auth/google/login", follow_redirects=False)
    assert res.status_code == 503


def test_google_login_aligns_127_to_localhost(monkeypatch):
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    monkeypatch.setattr(auth_router, "is_google_oauth_configured", lambda: True)
    monkeypatch.setattr(
        auth_router,
        "GOOGLE_REDIRECT_URI",
        "http://localhost:8000/auth/google/callback",
    )
    res = client.get("/auth/google/login?mode=signup", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["location"].startswith("http://localhost:8000/auth/google/login")


def test_google_login_aligns_localhost_to_127(monkeypatch):
    client = TestClient(app, base_url="http://localhost:8000")
    monkeypatch.setattr(auth_router, "is_google_oauth_configured", lambda: True)
    monkeypatch.setattr(
        auth_router,
        "GOOGLE_REDIRECT_URI",
        "http://127.0.0.1:8000/auth/google/callback",
    )
    res = client.get("/auth/google/login?mode=login&next=%2Fticketandagentrunner.html", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["location"].startswith("http://127.0.0.1:8000/auth/google/login")


def test_google_login_and_callback_flow(monkeypatch):
    client = TestClient(app, base_url="http://localhost:8000")
    monkeypatch.setattr(auth_router, "is_google_oauth_configured", lambda: True)
    monkeypatch.setattr(
        auth_router,
        "GOOGLE_REDIRECT_URI",
        "http://localhost:8000/auth/google/callback",
    )

    async def _fake_authorize_redirect(request, redirect_uri, **kwargs):
        assert redirect_uri == "http://localhost:8000/auth/google/callback"
        return RedirectResponse(url="https://accounts.google.com/o/oauth2/auth", status_code=302)

    async def _fake_authorize_access_token(request):
        return {
            "access_token": "fake-access-token",
            "userinfo": {
                "email": "gyanendra@gmail.com",
                "name": "Gyanendra",
                "picture": "https://example.com/avatar.png",
            },
        }

    monkeypatch.setattr(auth_router.oauth.google, "authorize_redirect", _fake_authorize_redirect)
    monkeypatch.setattr(
        auth_router.oauth.google,
        "authorize_access_token",
        _fake_authorize_access_token,
    )

    login_res = client.get("/auth/google/login", follow_redirects=False)
    assert login_res.status_code == 302
    assert "accounts.google.com" in login_res.headers["location"]

    cb_res = client.get("/auth/google/callback", follow_redirects=False)
    assert cb_res.status_code == 302
    assert cb_res.headers["location"] == "/userdashboard.html"

    me_res = client.get("/auth/me")
    assert me_res.status_code == 200
    user = me_res.json()["user"]
    assert user["email"] == "gyanendra@gmail.com"
    assert user["name"] == "Gyanendra"
    assert user["picture"] == "https://example.com/avatar.png"
    assert user["provider"] == "google"


def test_google_callback_oauth_error_redirects_to_landing(monkeypatch):
    client = TestClient(app, base_url="http://localhost:8000")

    async def _failing_token(request):
        raise OAuthError(error="access_denied", description="User cancelled login")

    monkeypatch.setattr(auth_router.oauth.google, "authorize_access_token", _failing_token)
    res = client.get("/auth/google/callback", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["location"].startswith("/landing.html?auth_error=")
