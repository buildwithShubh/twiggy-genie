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
