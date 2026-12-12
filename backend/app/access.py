"""Production API entry point for a trusted, authenticating reverse proxy."""
import os
from secrets import compare_digest

from fastapi import HTTPException, Request


def require_access(request: Request):
    if request.url.path.startswith("/api/core/"):
        # Every core route requires a database-backed identity, including in development.
        return
    if request.url.path in {"/", "/health"}:
        return
    if os.getenv("LEDGERHEART_DATABASE_URL"):
        raise HTTPException(404, "Demo routes are isolated from company deployments")
    if os.getenv("ENVIRONMENT", "").lower() != "production":
        return
    expected = os.getenv("LEDGERHEART_API_TOKEN")
    if not expected:
        raise HTTPException(503, "Production API access is not configured")
    supplied = request.headers.get("Authorization", "")
    if not compare_digest(supplied.encode(), ("Bearer " + expected).encode()):
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
