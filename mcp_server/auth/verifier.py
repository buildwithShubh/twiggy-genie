"""Bearer-token verification for MCP, using the same JWTs as the REST API."""
import asyncio

from mcp.server.auth.provider import AccessToken, TokenVerifier

from backend.app.auth.security import authenticate
from backend.app.database.session import session_scope
from backend.app.services.errors import DomainError


def _verify(token: str) -> AccessToken | None:
    try:
        with session_scope() as db:
            user, claims = authenticate(db, token, allow_mcp=True, track_use=True)
            return AccessToken(token=token, client_id=user.id, scopes=[], expires_at=claims["exp"], subject=user.id)
    except DomainError:
        return None


class JwtTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        return await asyncio.to_thread(_verify, token)
