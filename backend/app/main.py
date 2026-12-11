"""Freight Invoice Auditor — FastAPI application."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import health, auth, clients, agreements, shipments, invoices, findings, disputes, audit, extraction, workflow, dashboard, uploads
from app.core.config import settings

logger = logging.getLogger(__name__)

# Placeholder / insecure values that must never be used as a JWT signing secret.
INSECURE_SECRET_VALUES = {
    "",
    "change-me",
    "change-me-to-a-strong-random-secret-in-production",
    "development-secret",
    "insecure",
    "secret",
    "your-secret-key",
    None,
}


def _validate_startup_security() -> None:
    """Fail fast at startup if security-critical config is missing or insecure."""
    problems: list[str] = []

    if settings.secret_key in INSECURE_SECRET_VALUES:
        problems.append(
            "SECRET_KEY is missing or still set to an insecure placeholder value. "
            "Set a strong random secret in .env before starting."
        )
    if len(settings.secret_key or "") < 32:
        problems.append(
            "SECRET_KEY is too short (minimum 32 characters). Use a strong random secret."
        )

    if problems:
        for problem in problems:
            logger.error("STARTUP SECURITY CHECK FAILED: %s", problem)
        raise RuntimeError("Startup security check failed: " + " | ".join(problems))


app = FastAPI(
    title="Freight Invoice Auditor",
    description="Agentic AI freight invoice audit MVP",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(clients.router, prefix="/clients", tags=["clients"])
app.include_router(agreements.router, prefix="/agreements", tags=["agreements"])
app.include_router(shipments.router, prefix="/shipments", tags=["shipments"])
app.include_router(invoices.router, prefix="/invoices", tags=["invoices"])
app.include_router(findings.router, prefix="/findings", tags=["findings"])
app.include_router(disputes.router, prefix="/disputes", tags=["disputes"])
app.include_router(audit.router, prefix="/audit", tags=["audit"])
app.include_router(extraction.router, prefix="/extraction", tags=["extraction"])
app.include_router(workflow.router, prefix="/workflow", tags=["workflow"])
app.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
app.include_router(uploads.router, prefix="/uploads", tags=["uploads"])


@app.on_event("startup")
def _startup_security_check():
    _validate_startup_security()


@app.get("/", tags=["root"])
def root():
    return {"service": "Freight Invoice Auditor", "status": "ok", "version": "0.1.0"}


def main():
    _validate_startup_security()
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)


if __name__ == "__main__":
    main()
