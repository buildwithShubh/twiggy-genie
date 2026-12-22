"""Background task that advances order statuses even when nobody is looking."""
import asyncio
import logging

from sqlalchemy import select

from backend.app.database.session import session_scope
from backend.app.models import Order
from backend.app.services import orders

log = logging.getLogger("twiggy.simulator")


def tick() -> None:
    with session_scope() as db:
        stmt = select(Order).where(Order.status.not_in(["DELIVERED", "CANCELLED"])).with_for_update(skip_locked=True)
        for order in db.scalars(stmt):
            orders.sync_status(order)


async def run(interval: float = 5.0) -> None:
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:  # keep the loop alive; the next tick retries
            log.exception("order simulator tick failed")
        await asyncio.sleep(interval)
