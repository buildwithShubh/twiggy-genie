import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.auth.deps import current_user, token_from_header
from backend.app.auth.security import authenticate
from backend.app.database.session import get_db, session_scope
from backend.app.models import User
from backend.app.schemas.commerce import CartOut, DishOut, MenuResult, OrderOut, PreviewOut, SearchResult
from backend.app.services import cart, catalog, orders

router = APIRouter(prefix="/api", tags=["commerce"])


class CartItemIn(BaseModel):
    dish_id: str = Field(min_length=1, max_length=10)
    quantity: int = Field(default=1, ge=0, le=cart.MAX_QUANTITY)
    mode: Literal["add", "set"] = "add"
    replace_cart: bool = False
    allow_over_budget: bool = False


class PlaceIn(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=64)
    accept_over_budget: bool = False
    accept_high_value: bool = False


@router.get("/restaurants", response_model=SearchResult)
def search(
    city: str | None = None, cuisine: str | None = None, q: str | None = Query(None, max_length=80),
    diet: str | None = Query(None, pattern="^(veg|jain|nonveg)$"),
    veg_type: str | None = Query(None, pattern="^(veg|egg|nonveg)$"),
    max_price: int | None = Query(None, gt=0), min_rating: float | None = Query(None, ge=0, le=5),
    max_eta_minutes: int | None = Query(None, gt=0), include_closed: bool = False,
    limit: int = Query(24, ge=1, le=120), user: User = Depends(current_user), db: Session = Depends(get_db, scope="function"),
):
    return catalog.search_restaurants(
        db, user, city=city, cuisine=cuisine, query=q, diet=diet, veg_type=veg_type, max_price=max_price,
        min_rating=min_rating, max_eta_minutes=max_eta_minutes, include_closed=include_closed, limit=limit)


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuResult)
def menu(restaurant_id: str, safe_only: bool = False, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return catalog.get_menu(db, user, restaurant_id, safe_only=safe_only)


@router.get("/dishes/{dish_id}", response_model=DishOut)
def dish(dish_id: str, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    """Dish details, including availability, allergen and Jain checks for this user."""
    return catalog.get_dish(db, user, dish_id)


@router.get("/cart", response_model=CartOut)
def get_cart(user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return cart.view_cart(db, user)


@router.post("/cart/items", response_model=CartOut)
def add_item(item: CartItemIn, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return cart.add_to_cart(db, user, **item.model_dump())


@router.delete("/cart/items/{dish_id}", response_model=CartOut)
def remove_item(dish_id: str, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return cart.add_to_cart(db, user, dish_id, 0, mode="set")


@router.delete("/cart", response_model=CartOut)
def clear_cart(user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return cart.clear(db, user)


@router.post("/orders/preview", response_model=PreviewOut)
def preview(user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return orders.preview_order(db, user)


@router.post("/orders", response_model=OrderOut, status_code=201)
def place(body: PlaceIn, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return orders.place_order(db, user, **body.model_dump())


@router.get("/orders", response_model=list[OrderOut])
def history(user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return orders.list_orders(db, user)


@router.get("/orders/{order_id}", response_model=OrderOut)
def track(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return orders.track_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")):
    return orders.cancel_order(db, user, order_id)


def _read_order(token: str, order_id: str) -> OrderOut:
    with session_scope() as db:  # re-authenticates, so logout ends the stream
        return orders.track_order(db, authenticate(db, token)[0], order_id)


@router.get("/orders/{order_id}/events")
async def events(order_id: str, token: str = Depends(token_from_header)):
    """Live tracking over Server-Sent Events."""
    first = await asyncio.to_thread(_read_order, token, order_id)

    async def stream():
        current = first
        last = None
        while True:
            if current.status != last:
                last = current.status
                yield f"data: {current.model_dump_json()}\n\n"
            if current.status in ("DELIVERED", "CANCELLED"):
                return
            await asyncio.sleep(2)
            current = await asyncio.to_thread(_read_order, token, order_id)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
