"""FastAPI application entrypoint for TeamFlow (API + Frontend static hosting)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from src.api.routers.auth import router as auth_router
from src.api.routers.workflows import router as workflows_router
from src.config import (
    BASE_DIR,
    MODEL_NAME,
    SECRET_KEY,
    get_llm_api_key,
    is_google_oauth_configured,
)

FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="TeamFlow Agent API", version="1.0.0")

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="lax",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:5500",
        "http://127.0.0.1:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(workflows_router)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "gemini_configured": bool(get_llm_api_key(required=False)),
        "google_oauth_configured": is_google_oauth_configured(),
        "model": MODEL_NAME,
    }


def _serve_frontend_file(filename: str) -> FileResponse:
    return FileResponse(FRONTEND_DIR / filename)


@app.get("/", include_in_schema=False)
def serve_root():
    return _serve_frontend_file("landing.html")


@app.get("/landing.html", include_in_schema=False)
def serve_landing():
    return _serve_frontend_file("landing.html")


@app.get("/userdashboard.html", include_in_schema=False)
def serve_dashboard():
    return _serve_frontend_file("userdashboard.html")


@app.get("/ticketandagentrunner.html", include_in_schema=False)
def serve_runner():
    return _serve_frontend_file("ticketandagentrunner.html")


@app.get("/comparisonmetrics.html", include_in_schema=False)
def serve_comparison():
    return _serve_frontend_file("comparisonmetrics.html")


@app.get("/app.js", include_in_schema=False)
def serve_app_js():
    return _serve_frontend_file("app.js")


if FRONTEND_DIR.exists():
    app.mount("/frontend", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
