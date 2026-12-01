"""FastAPI application entrypoint for TeamFlow."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routers.workflows import router as workflows_router

app = FastAPI(title="TeamFlow Agent API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:5500",
        "http://127.0.0.1:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(workflows_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}