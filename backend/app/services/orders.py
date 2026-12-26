"""Preview, place, track and cancel. place_order is only possible with a live confirmation."""
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import Confirmation, Order, User
from backend.app.schemas.commerce import CartOut, OrderOut, PreviewOut
from backend.app.services import cart as carts
from backend.app.services.errors import DomainError

FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE = {"PLACED", "ACCEPTED"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _snapshot(user: User, cart: CartOut) -> str:
    payload = {"r": cart.restaurant_id, "i": [[l.dish_id, l.quantity, l.unit_price] for l in cart.items],
               "t": cart.total, "a": user.address, "c": user.city, "d": user.diet,
               "al": sorted(user.allergens), "b": user.default_budget}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _checked_cart(db: Session, user: User) -> tuple[object, CartOut]:
    cart_row = carts.lock_cart(db, user)
    cart = carts.view(db, user, cart_row)
    if not cart.items:
        raise DomainError("EMPTY_CART", "Your cart is empty.")
    if cart.issues:
        raise DomainError("CART_INVALID", "; ".join(cart.issues), {"issues": cart.issues})
    if not user.address.strip():
        raise DomainError("ADDRESS_REQUIRED", "Add a delivery address in your profile first.")
    return cart_row, cart


def preview_order(db: Session, user: User) -> PreviewOut:
    cart_row, cart = _checked_cart(db, user)
    expires = _now() + timedelta(seconds=get_settings().confirmation_ttl_seconds)
    confirmation = Confirmation(
        id="cnf_" + secrets.token_urlsafe(24), user_id=user.id, cart_version=cart_row.version,
        snapshot_hash=_snapshot(user, cart), total=cart.total, over_budget=cart.over_budget,
        high_value=cart.high_value, expires_at=expires)
    db.add(confirmation)
    warnings = []
    if cart.over_budget:
        warnings.append(f"This exceeds your ₹{cart.budget_limit} budget; placing it needs accept_over_budget=true.")
    if cart.high_value:
        warnings.append(f"This is above ₹{get_settings().high_value_threshold}; placing it needs accept_high_value=true.")
    message = " ".join([f"Total ₹{cart.total}. Show this to the user and place only after they explicitly confirm.", *warnings])
    return PreviewOut(**cart.model_dump(), confirmation_id=confirmation.id, expires_at=expires,
                      delivery_address=user.address, message=message)


def place_order(db: Session, user: User, confirmation_id: str, *, accept_over_budget: bool = False,
                accept_high_value: bool = False) -> OrderOut:
    cart_row = carts.lock_cart(db, user)  # serialises concurrent attempts by this user
    confirmation = db.get(Confirmation, (confirmation_id or "").strip(), populate_existing=True)
    if not confirmation or confirmation.user_id != user.id:
        raise DomainError("INVALID_CONFIRMATION", "Unknown confirmation_id. Call preview_order first.")
    if confirmation.used_at:
        order = db.scalar(select(Order).where(Order.confirmation_id == confirmation.id))
        raise DomainError("CONFIRMATION_USED", "This confirmation has already been used.",
                          {"order_id": order.id if order else None})
    if confirmation.expires_at <= _now():
        raise DomainError("CONFIRMATION_EXPIRED", "The confirmation expired. Preview the order again.")
    if confirmation.cart_version != cart_row.version:
        raise DomainError("CONFIRMATION_STALE", "The cart changed after the preview. Preview the order again.")
    _, cart = _checked_cart(db, user)
    if confirmation.snapshot_hash != _snapshot(user, cart):
        raise DomainError("CONFIRMATION_STALE", "Prices or profile details changed. Preview the order again.")
    if cart.over_budget and not accept_over_budget:
        raise DomainError("BUDGET_EXCEEDED", f"₹{cart.total} exceeds your ₹{cart.budget_limit} budget. "
                          "With the user's explicit permission, retry with accept_over_budget=true.")
    if cart.high_value and not accept_high_value:
        raise DomainError("HIGH_VALUE_CONFIRMATION", f"₹{cart.total} is above ₹{get_settings().high_value_threshold}. "
                          "With the user's explicit permission, retry with accept_high_value=true.")

    claimed = db.execute(update(Confirmation).where(Confirmation.id == confirmation.id,
                                                    Confirmation.used_at.is_(None)).values(used_at=_now()))
    if claimed.rowcount != 1:
        raise DomainError("CONFIRMATION_USED", "This confirmation has already been used.")
    order = Order(id="ORD-" + secrets.token_hex(6).upper(), user_id=user.id, restaurant_id=cart.restaurant_id,
                  confirmation_id=confirmation.id, status="PLACED", items=[l.model_dump() for l in cart.items],
                  subtotal=cart.subtotal, delivery_fee=cart.delivery_fee, total=cart.total,
                  address=user.address, eta_minutes=cart.eta_minutes, created_at=_now())
    db.add(order)
    carts.clear(db, user)
    return to_out(db, order)


def sync_status(order: Order) -> None:
    """The simulator: status advances one step every ORDER_STEP_SECONDS and never goes backwards."""
    if order.status == "CANCELLED" or order.manual_status:  # an admin took control of this order
        return
    step = max(get_settings().order_step_seconds, 1)
    target = min(int((_now() - order.created_at).total_seconds() // step), len(FLOW) - 1)
    if target > FLOW.index(order.status):
        order.status = FLOW[target]


def to_out(db: Session, order: Order) -> OrderOut:
    sync_status(order)
    db.flush()
    if order.restaurant is None:
        db.refresh(order, ["restaurant"])
    return OrderOut(order_id=order.id, status=order.status, restaurant_id=order.restaurant_id,
                    restaurant_name=order.restaurant.name,
                    items=order.items, subtotal=order.subtotal, delivery_fee=order.delivery_fee,
                    total=order.total, delivery_address=order.address, eta_minutes=order.eta_minutes,
                    created_at=order.created_at, cancellable=order.status in CANCELLABLE)


def _owned(db: Session, user: User, order_id: str, lock: bool = False) -> Order:
    stmt = select(Order).where(Order.id == order_id.strip().upper(), Order.user_id == user.id)
    order = db.scalar(stmt.with_for_update() if lock else stmt)
    if not order:  # same answer whether it is missing or someone else's
        raise DomainError("NOT_FOUND", f"Order {order_id} was not found.")
    return order


def track_order(db: Session, user: User, order_id: str | None = None) -> OrderOut:
    if order_id:
        return to_out(db, _owned(db, user, order_id))
    latest = db.scalar(select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(1))
    if not latest:
        raise DomainError("NOT_FOUND", "You have no orders yet.")
    return to_out(db, latest)


def list_orders(db: Session, user: User) -> list[OrderOut]:
    stmt = select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(100)
    return [to_out(db, o) for o in db.scalars(stmt)]


def cancel_order(db: Session, user: User, order_id: str) -> OrderOut:
    order = _owned(db, user, order_id, lock=True)
    sync_status(order)
    if order.status not in CANCELLABLE:
        raise DomainError("NOT_CANCELLABLE", f"Order {order.id} is {order.status} and can no longer be cancelled.")
    order.status = "CANCELLED"
    return to_out(db, order)
