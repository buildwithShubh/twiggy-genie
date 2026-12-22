"""Genie chat: streams tool calls and reply text as Server-Sent Events."""
import asyncio
import json
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agent.genie_agent import run_turn
from backend.app.auth.deps import current_user, token_from_header
from backend.app.database.session import get_db
from backend.app.models import Conversation, User
from backend.app.services.errors import DomainError

router = APIRouter(prefix="/api/chat", tags=["genie agent"])
log = logging.getLogger("twiggy.chat")


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: str | None = Field(default=None, max_length=36)


@router.post("/stream")
async def stream(body: ChatIn, token: str = Depends(token_from_header), user: User = Depends(current_user),
                 db: Session = Depends(get_db, scope="function")):
    if body.conversation_id:
        found = db.get(Conversation, body.conversation_id)
        if not found or found.user_id != user.id:
            raise DomainError("NOT_FOUND", "Conversation not found.")
    queue: asyncio.Queue[dict | None] = asyncio.Queue()

    async def work() -> None:
        try:
            await run_turn(token, body.message, body.conversation_id, queue.put)
        except DomainError as exc:
            await queue.put({"type": "error", "message": exc.message})
        except Exception:
            log.exception("chat turn failed")
            await queue.put({"type": "error", "message": "Genie hit a problem. Please try again."})
        finally:
            await queue.put(None)

    async def events():
        task = asyncio.create_task(work())  # finishes even if the browser disconnects
        while (event := await queue.get()) is not None:
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        await task

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/conversations/{conversation_id}")
def history(conversation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    found = db.get(Conversation, conversation_id)
    if not found or found.user_id != user.id:
        raise DomainError("NOT_FOUND", "Conversation not found.")
    return {"conversation_id": found.id, "messages": found.messages}
