import hashlib
import hmac
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import McpToken, RevokedToken, User
from backend.app.services.errors import DomainError

_hasher = PasswordHasher()
ISSUER = "twiggy-genie"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (Argon2Error, InvalidHashError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(user_id: str, *, kind: str = "session", ttl: timedelta | None = None, jti: str | None = None) -> str:
    """kind="session": customer login (REST and MCP). kind="mcp": /mcp only. kind="admin": admin API only."""
    now = datetime.now(timezone.utc)
    default = timedelta(minutes=get_settings().admin_session_minutes if kind == "admin" else get_settings().jwt_ttl_minutes)
    claims = {"sub": user_id, "jti": jti or str(uuid.uuid4()), "iss": ISSUER, "iat": now, "typ": kind,
              "exp": now + (ttl or default)}
    return jwt.encode(claims, get_settings().jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], issuer=ISSUER,
                          options={"require": ["sub", "jti", "exp"]})
    except jwt.PyJWTError as exc:
        raise DomainError("UNAUTHENTICATED", "Invalid or expired token.") from exc


def authenticate(db: Session, token: str, *, allow_mcp: bool = False, allow_admin: bool = False,
                 track_use: bool = False) -> tuple[User, dict]:
    """The only way identity is established.
    Customer REST accepts "session" tokens; MCP also accepts "mcp" tokens; the admin API accepts "admin" tokens.
    Roles and account status are read from the database on every call, never trusted from the token."""
    claims = decode_token(token)
    user = db.get(User, claims["sub"])
    if not user or db.get(RevokedToken, claims["jti"]):
        raise DomainError("UNAUTHENTICATED", "Invalid or expired token.")
    if not user.is_active:
        raise DomainError("UNAUTHENTICATED", "This account has been disabled.")
    kind = claims.get("typ", "session")
    if kind == "admin":
        if not allow_admin or user.role != "admin":
            raise DomainError("UNAUTHENTICATED", "This token is not valid here.")
    elif user.role != "customer":
        raise DomainError("UNAUTHENTICATED", "Invalid or expired token.")  # administrators have no customer sessions
    elif kind == "mcp":
        if not allow_mcp:
            raise DomainError("UNAUTHENTICATED", "This token is only valid for the MCP endpoint.")
        row = db.get(McpToken, claims["jti"])
        now = datetime.now(timezone.utc)
        if (not row or row.user_id != user.id or row.revoked_at is not None or row.expires_at <= now
                or (row.token_hash and not hmac.compare_digest(row.token_hash, token_digest(token)))):
            raise DomainError("UNAUTHENTICATED", "This MCP token was revoked or has expired.")
        if track_use:
            row.use_count += 1
            row.last_used_at = now
    return user, claims


def revoke(db: Session, claims: dict) -> None:
    db.merge(RevokedToken(jti=claims["jti"], expires_at=datetime.fromtimestamp(claims["exp"], timezone.utc)))
