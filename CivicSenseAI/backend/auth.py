"""
Deliberately simple admin auth for a hackathon build:
- one hardcoded admin (admin / 123) as specified in the project brief
- in-memory bearer-token session (no JWT, no hashing library)
Swap for real hashed-password + JWT auth before any real deployment.
"""
import secrets
from datetime import datetime, timedelta
from fastapi import Header, HTTPException

ADMIN_USER_ID = "admin"
ADMIN_PASSWORD = "123"
SESSION_HOURS = 6

_sessions: dict[str, datetime] = {}  # token -> expires_at


def login(user_id: str, password: str) -> str:
    if user_id != ADMIN_USER_ID or password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid admin credentials")
    token = secrets.token_hex(24)
    _sessions[token] = datetime.now() + timedelta(hours=SESSION_HOURS)
    return token


def _is_valid(token: str) -> bool:
    expires = _sessions.get(token)
    if not expires:
        return False
    if datetime.now() > expires:
        _sessions.pop(token, None)
        return False
    return True


def require_admin(authorization: str = Header(default="")) -> str:
    """FastAPI dependency: validates 'Authorization: Bearer <token>'."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing admin bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    if not _is_valid(token):
        raise HTTPException(status_code=401, detail="Invalid or expired admin session")
    return token
