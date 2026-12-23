"""Create, list and revoke the caller's own MCP bearer tokens. Requires a normal login session."""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.auth import security
from backend.app.auth.deps import current_user
from backend.app.config import get_settings
from backend.app.database.session import get_db
from backend.app.models import McpToken, User
from backend.app.services.errors import DomainError

router = APIRouter(prefix="/api/mcp-tokens", tags=["mcp tokens"])


class TokenCreate(BaseModel):
    label: str = Field(default="MCP client", min_length=1, max_length=60)
    expires_in_days: int | None = Field(default=None, ge=1)


class TokenInfo(BaseModel):
    id: str
    label: str
    created_at: datetime
    expires_at: datetime
    last_used_at: datetime | None
    status: str  # active | expired | revoked


class TokenCreated(TokenInfo):
    token: str = Field(description="Shown only once; it cannot be retrieved later.")


class McpInfo(BaseModel):
    mcp_url: str
    tools: list[str]
    default_days: int
    max_days: int


def _info(row: McpToken) -> TokenInfo:
    now = datetime.now(timezone.utc)
    status = "revoked" if row.revoked_at else "expired" if row.expires_at <= now else "active"
    return TokenInfo(id=row.id, label=row.label, created_at=row.created_at, expires_at=row.expires_at,
                     last_used_at=row.last_used_at, status=status)


TOOLS = ["search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"]


@router.get("/info", response_model=McpInfo)
def info(request: Request, user: User = Depends(current_user)):
    s = get_settings()
    base = s.public_base_url.rstrip("/") or str(request.base_url).rstrip("/")
    return McpInfo(mcp_url=f"{base}/mcp", tools=TOOLS, default_days=s.mcp_token_default_days, max_days=s.mcp_token_max_days)


@router.get("", response_model=list[TokenInfo])
def list_tokens(user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    rows = db.scalars(select(McpToken).where(McpToken.user_id == user.id).order_by(McpToken.created_at.desc()).limit(50))
    return [_info(r) for r in rows]


@router.post("", response_model=TokenCreated, status_code=201)
def create_token(data: TokenCreate, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    s = get_settings()
    days = data.expires_in_days or s.mcp_token_default_days
    if days > s.mcp_token_max_days:
        raise DomainError("INVALID_INPUT", f"Tokens can last at most {s.mcp_token_max_days} days.")
    now = datetime.now(timezone.utc)
    active = db.scalar(select(func.count()).select_from(McpToken).where(
        McpToken.user_id == user.id, McpToken.revoked_at.is_(None), McpToken.expires_at > now))
    if active >= s.mcp_tokens_per_user:
        raise DomainError("LIMIT_REACHED", f"You already have {active} active tokens. Revoke one first.")
    ttl = timedelta(days=days)
    row = McpToken(id=str(uuid.uuid4()), user_id=user.id, label=data.label.strip() or "MCP client",
                   created_at=now, expires_at=now + ttl)
    db.add(row)
    db.flush()
    token = security.create_token(user.id, kind="mcp", ttl=ttl, jti=row.id)
    return TokenCreated(**_info(row).model_dump(), token=token)


@router.delete("/{token_id}", status_code=204)
def revoke_token(token_id: str, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    row = db.get(McpToken, token_id)
    if not row or row.user_id != user.id:  # same answer for "not yours" and "does not exist"
        raise DomainError("NOT_FOUND", "No such token.")
    if row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
