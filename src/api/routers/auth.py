"""Authentication routes: Google OAuth 2.0 (Authlib) and workspace email sessions."""

from typing import Any, Dict, Optional
from urllib.parse import quote, urlencode, urlparse

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from src.api.core.oauth import oauth
from src.config import GOOGLE_REDIRECT_URI, is_google_oauth_configured
from src.db import get_db, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class SignupRequest(BaseModel):
    email: str
    password: str
    name: Optional[str] = None


def _sanitize_next_path(next_path: Optional[str]) -> str:
    """Allow only safe relative redirects within the app."""
    if not next_path:
        return "/userdashboard.html"
    candidate = next_path.strip()
    if candidate.startswith("/") and not candidate.startswith("//"):
        return candidate
    return "/userdashboard.html"


def _normalize_user_session(raw_user: Dict[str, Any]) -> Dict[str, Any]:
    email = str(raw_user.get("email", "")).strip()
    name = str(raw_user.get("name", "")).strip() or (email.split("@")[0] if email else "User")
    return {
        "email": email,
        "name": name,
        "picture": str(raw_user.get("picture", "") or ""),
        "provider": str(raw_user.get("provider", "email")),
    }


@router.get("/status")
def auth_status(request: Request):
    """Return OAuth configuration state and the current session user, if any."""
    user = request.session.get("user")
    return {
        "google_oauth_configured": is_google_oauth_configured(),
        "authenticated": bool(user),
        "user": user,
    }


@router.get("/me")
def get_me(request: Request):
    """Return the authenticated user from the session cookie."""
    user = request.session.get("user")
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
        )
    return {"authenticated": True, "user": user}


@router.post("/login")
def email_login(body: LoginRequest, request: Request):
    """Authenticate an existing workspace account with email and password."""
    email = body.email.strip().lower()
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid work email.")
    if not body.password:
        raise HTTPException(status_code=400, detail="Password is required.")

    db = get_db()
    record = db.get_user(email)
    if not record or not record.get("password_hash") or not verify_password(body.password, record["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    db.update_last_login(email)
    user = _normalize_user_session(record)
    request.session["user"] = user
    return {"authenticated": True, "user": user}


@router.post("/signup", status_code=201)
def email_signup(body: SignupRequest, request: Request):
    """Create a workspace account in SQLite and start an authenticated session."""
    email = body.email.strip().lower()
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid work email.")
    if len(body.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")

    db = get_db()
    if db.get_user(email) is not None:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    name = (body.name or "").strip() or email.split("@")[0]
    record = db.create_user(
        email=email,
        name=name,
        password_hash=hash_password(body.password),
        provider="email",
    )
    user = _normalize_user_session(record)
    request.session["user"] = user
    return {"authenticated": True, "user": user}


@router.post("/logout")
def logout(request: Request):
    """Clear the current user session."""
    request.session.clear()
    return {"ok": True}


@router.get("/google/login")
async def google_login(
    request: Request,
    mode: str = Query(default="login"),
    next: Optional[str] = Query(default=None),
):
    """Initiate Google OAuth 2.0 Authorization Code flow."""
    if not is_google_oauth_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on the server.",
        )

    # Align localhost vs 127.0.0.1 before writing OAuth state into the session cookie
    # so the callback host matches both Google's registered redirect URI and the cookie domain.
    if GOOGLE_REDIRECT_URI:
        parsed_redirect = urlparse(GOOGLE_REDIRECT_URI)
        req_host = request.url.hostname
        loopback_hosts = {"127.0.0.1", "localhost"}
        if (
            req_host in loopback_hosts
            and parsed_redirect.hostname in loopback_hosts
            and req_host != parsed_redirect.hostname
            and request.url.port == parsed_redirect.port
        ):
            params = {}
            if mode:
                params["mode"] = mode
            if next:
                params["next"] = next
            target = f"{parsed_redirect.scheme}://{parsed_redirect.netloc}/auth/google/login"
            if params:
                target = f"{target}?{urlencode(params)}"
            return RedirectResponse(url=target, status_code=302)

    request.session["auth_next"] = _sanitize_next_path(next)
    redirect_uri = GOOGLE_REDIRECT_URI or str(request.url_for("google_callback"))
    extra_params: Dict[str, str] = {}
    if mode == "signup":
        extra_params["prompt"] = "select_account"
    return await oauth.google.authorize_redirect(request, redirect_uri, **extra_params)


@router.get("/google/callback", name="google_callback")
async def google_callback(request: Request):
    """Handle Google OAuth callback, establish user session, and redirect to dashboard."""
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as exc:
        msg = f"Google OAuth error: {exc.error}"
        if exc.description:
            msg = f"{msg} - {exc.description}"
        return RedirectResponse(
            url=f"/landing.html?auth_error={quote(msg)}",
            status_code=302,
        )

    user_info = token.get("userinfo")
    if not user_info:
        try:
            user_info = await oauth.google.userinfo(token=token)
        except Exception:
            user_info = None

    if not user_info or not user_info.get("email"):
        return RedirectResponse(
            url="/landing.html?auth_error=" + quote("Failed to retrieve user information from Google."),
            status_code=302,
        )

    persisted = get_db().upsert_google_user(
        email=str(user_info.get("email", "")),
        name=str(user_info.get("name") or ""),
        picture=str(user_info.get("picture") or ""),
    )
    user = _normalize_user_session(persisted)
    request.session["user"] = user
    next_path = _sanitize_next_path(request.session.pop("auth_next", "/userdashboard.html"))
    return RedirectResponse(url=next_path, status_code=302)
