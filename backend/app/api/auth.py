from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.app.auth import security
from backend.app.auth.deps import current_user, token_from_header
from backend.app.config import get_settings
from backend.app.database.session import get_db
from backend.app.models import User
from backend.app.schemas.auth import (EvalProfileIn, EvalTokenOut, LoginIn, ProfileFields, ProfileOut,
                                      RegisterIn, TokenOut)
from backend.app.services import ratelimit, users
from backend.app.services.errors import DomainError

router = APIRouter(prefix="/api", tags=["auth and profile"])


def _session_for(user: User) -> TokenOut:
    return TokenOut(token=security.create_token(user.id), user=ProfileOut.model_validate(user))


@router.post("/auth/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db, scope="function")):
    ratelimit.check(f"register:{ratelimit.client_ip(request)}", get_settings().rate_limit_register_per_min)
    return _session_for(users.register(db, data))


@router.post("/auth/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db, scope="function")):
    ratelimit.check(f"login:{ratelimit.client_ip(request)}:{data.email.lower()}", get_settings().rate_limit_login_per_min)
    return _session_for(users.login(db, data.email, data.password))


@router.post("/auth/logout", status_code=204)
def logout(token: str = Depends(token_from_header), db: Session = Depends(get_db, scope="function")):
    _, claims = security.authenticate(db, token)
    security.revoke(db, claims)


@router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = Depends(current_user)):
    return user


@router.put("/profile", response_model=ProfileOut)
def put_profile(data: ProfileFields, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return users.update_profile(db, user, data)


@router.post("/eval/token", response_model=EvalTokenOut)
def eval_token(profile: EvalProfileIn, request: Request, db: Session = Depends(get_db, scope="function")):
    """Create a fresh user with this profile. The token works for REST and as an MCP bearer token."""
    if not get_settings().enable_eval_endpoint:
        raise DomainError("NOT_FOUND", "Evaluation endpoint is disabled.")
    ratelimit.check(f"eval:{ratelimit.client_ip(request)}", get_settings().rate_limit_eval_token_per_min)
    return EvalTokenOut(token=security.create_token(users.create_eval_user(db, profile).id))
