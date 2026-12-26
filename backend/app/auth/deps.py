from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.auth.security import authenticate
from backend.app.database.session import get_db
from backend.app.models import User
from backend.app.services.errors import DomainError

bearer = HTTPBearer(auto_error=False)


def token_from_header(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if not credentials:
        raise DomainError("UNAUTHENTICATED", "Bearer token required.")
    return credentials.credentials


def current_user(token: str = Depends(token_from_header), db: Session = Depends(get_db, scope="function")) -> User:
    return authenticate(db, token)[0]


def admin_user(token: str = Depends(token_from_header), db: Session = Depends(get_db, scope="function")) -> User:
    """Administrator-only routes. A valid customer token gets 403, a missing or bad one 401; the role is read from the DB."""
    from backend.app.auth import security  # local import keeps module import order simple
    claims = security.decode_token(token)
    if claims.get("typ") != "admin":
        security.authenticate(db, token, allow_mcp=True)  # raises 401 if it is not even a valid customer credential
        raise DomainError("FORBIDDEN", "Administrator access required.")
    return security.authenticate(db, token, allow_admin=True)[0]
