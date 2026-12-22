import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import RevokedToken, User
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


def create_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": user_id, "jti": str(uuid.uuid4()), "iss": ISSUER, "iat": now,
              "exp": now + timedelta(minutes=get_settings().jwt_ttl_minutes)}
    return jwt.encode(claims, get_settings().jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], issuer=ISSUER,
                          options={"require": ["sub", "jti", "exp"]})
    except jwt.PyJWTError as exc:
        raise DomainError("UNAUTHENTICATED", "Invalid or expired token.") from exc


def authenticate(db: Session, token: str) -> tuple[User, dict]:
    """The only way identity is established, for REST and MCP alike."""
    claims = decode_token(token)
    user = db.get(User, claims["sub"])
    if not user or db.get(RevokedToken, claims["jti"]):
        raise DomainError("UNAUTHENTICATED", "Invalid or expired token.")
    return user, claims


def revoke(db: Session, claims: dict) -> None:
    db.merge(RevokedToken(jti=claims["jti"], expires_at=datetime.fromtimestamp(claims["exp"], timezone.utc)))
