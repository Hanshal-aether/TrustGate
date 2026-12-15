"""Rate limit, request size cap and basic security headers."""
import hashlib
import os

from fastapi import Request
from fastapi.responses import JSONResponse

from app.redis_client import record_and_count

MAX_BODY = int(os.getenv("MAX_BODY_BYTES", "65536"))


async def guard(request: Request, call_next):
    if request.url.path not in ("/", "/health"):
        size = request.headers.get("content-length")
        if size and size.isdigit() and int(size) > int(os.getenv("MAX_BODY_BYTES", MAX_BODY)):
            return JSONResponse({"detail": "Request too large"}, status_code=413)
        limit = int(os.getenv("RATE_LIMIT_PER_MIN", "600"))
        who = request.headers.get("x-api-key") or request.headers.get("x-admin-token") or (request.client.host if request.client else "?")
        if record_and_count(f"rl:{hashlib.sha1(who.encode()).hexdigest()[:16]}", window_seconds=60) > limit:
            return JSONResponse({"detail": "Too many requests"}, status_code=429, headers={"Retry-After": "60"})
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("Cache-Control", "no-store")
    return resp
