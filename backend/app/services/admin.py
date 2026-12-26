"""Administrator operations. Every number here is computed from the database; nothing is canned."""
import re
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from backend.app.auth import security
from backend.app.config import get_settings
from backend.app.models import (Cart, CartItem, Dish, McpToken, Order, Restaurant, User)
from backend.app.schemas.admin import DishIn, DishPatch, RestaurantIn, RestaurantPatch
from backend.app.services import orders as order_service
from backend.app.services.catalog import like_escape
from backend.app.services.errors import DomainError

PENDING = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY")
STATUSES = [*order_service.FLOW, "CANCELLED"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _tz() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def _local(dt: datetime) -> datetime:
    return dt.astimezone(_tz())


def _sync_all(db: Session) -> None:
    """Bring every unfinished order up to date with the simulator before anything is counted."""
    for order in db.scalars(select(Order).where(Order.status.in_(PENDING), Order.manual_status.is_(False))):
        order_service.sync_status(order)
    db.flush()


# ---------- orders ----------
def order_row(order: Order, user: User | None = None, restaurant: Restaurant | None = None, detail: bool = False) -> dict:
    user = user or order.__dict__.get("user")
    row = {
        "order_id": order.id, "status": order.status, "total": order.total, "created_at": order.created_at,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else None,
        "customer_id": order.user_id,
        "customer_name": user.full_name if user else None,
        "customer_email": user.email if user else None,
        "item_count": sum(int(i.get("quantity", 0)) for i in order.items),
        "manual_status": order.manual_status,
    }
    if detail:
        row.update(items=order.items, subtotal=order.subtotal, delivery_fee=order.delivery_fee,
                   delivery_address=order.address, eta_minutes=order.eta_minutes,
                   next_status=next_status(order.status), cancellable=order.status not in ("DELIVERED", "CANCELLED"),
                   allowed_statuses=allowed_statuses(order.status))
    return row


def next_status(status: str) -> str | None:
    if status in order_service.FLOW and status != order_service.FLOW[-1]:
        return order_service.FLOW[order_service.FLOW.index(status) + 1]
    return None


def allowed_statuses(status: str) -> list[str]:
    if status not in order_service.FLOW or status == "DELIVERED":
        return []
    return order_service.FLOW[order_service.FLOW.index(status) + 1:]


def _parse_day(value: str | None, end: bool = False) -> datetime | None:
    if not value:
        return None
    try:
        d = date.fromisoformat(value)
    except ValueError as exc:
        raise DomainError("VALIDATION", f"Invalid date '{value}'. Use YYYY-MM-DD.") from exc
    start = datetime(d.year, d.month, d.day, tzinfo=_tz())
    return (start + timedelta(days=1) if end else start).astimezone(timezone.utc)


def list_orders(db: Session, *, q: str | None, status: str | None, customer: str | None, date_from: str | None,
                date_to: str | None, limit: int, offset: int) -> dict:
    _sync_all(db)
    stmt = (select(Order, User, Restaurant).join(User, User.id == Order.user_id)
            .join(Restaurant, Restaurant.id == Order.restaurant_id))
    if status:
        if status.upper() not in STATUSES:
            raise DomainError("VALIDATION", f"Unknown status '{status}'.")
        stmt = stmt.where(Order.status == status.upper())
    if customer:
        pat = f"%{like_escape(customer.strip())}%"
        stmt = stmt.where(or_(User.email.ilike(pat, escape="\\"), User.full_name.ilike(pat, escape="\\"),
                              Order.user_id == customer.strip()))
    if q:
        pat = f"%{like_escape(q.strip())}%"
        stmt = stmt.where(or_(Order.id.ilike(pat, escape="\\"), User.email.ilike(pat, escape="\\"),
                              User.full_name.ilike(pat, escape="\\"), Restaurant.name.ilike(pat, escape="\\")))
    if start := _parse_day(date_from):
        stmt = stmt.where(Order.created_at >= start)
    if end := _parse_day(date_to, end=True):
        stmt = stmt.where(Order.created_at < end)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(Order.created_at.desc()).limit(limit).offset(offset)).all()
    return {"total": total, "items": [order_row(o, u, r) for o, u, r in rows]}


def _order(db: Session, order_id: str, lock: bool = False) -> Order:
    stmt = select(Order).where(Order.id == order_id.strip().upper())
    order = db.scalar(stmt.with_for_update() if lock else stmt)
    if not order:
        raise DomainError("NOT_FOUND", f"Order {order_id} was not found.")
    return order


def order_detail(db: Session, order_id: str) -> dict:
    order = _order(db, order_id)
    order_service.sync_status(order)
    db.flush()
    return order_row(order, db.get(User, order.user_id), db.get(Restaurant, order.restaurant_id), detail=True)


def set_order_status(db: Session, order_id: str, status: str) -> dict:
    status = (status or "").strip().upper()
    order = _order(db, order_id, lock=True)
    order_service.sync_status(order)
    if status == "CANCELLED":
        return cancel_order(db, order_id)
    if status not in order_service.FLOW:
        raise DomainError("VALIDATION", f"Unknown status '{status}'.")
    if order.status in ("DELIVERED", "CANCELLED"):
        raise DomainError("CONFLICT", f"Order {order.id} is {order.status} and can no longer change.")
    if order_service.FLOW.index(status) <= order_service.FLOW.index(order.status):
        raise DomainError("CONFLICT", f"Order {order.id} is already {order.status}; status can only move forward.")
    order.status = status
    order.manual_status = True
    db.flush()
    return order_detail(db, order.id)


def cancel_order(db: Session, order_id: str) -> dict:
    order = _order(db, order_id, lock=True)
    order_service.sync_status(order)
    if order.status in ("DELIVERED", "CANCELLED"):
        raise DomainError("CONFLICT", f"Order {order.id} is {order.status} and cannot be cancelled.")
    order.status = "CANCELLED"
    order.manual_status = True
    db.flush()
    return order_detail(db, order.id)


# ---------- overview and analytics ----------
def overview(db: Session) -> dict:
    _sync_all(db)
    by_status = dict(db.execute(select(Order.status, func.count()).group_by(Order.status)).all())
    revenue = db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(Order.status != "CANCELLED")) or 0
    delivered = by_status.get("DELIVERED", 0)
    recent = db.execute(select(Order, User, Restaurant).join(User, User.id == Order.user_id)
                        .join(Restaurant, Restaurant.id == Order.restaurant_id)
                        .order_by(Order.created_at.desc()).limit(8)).all()
    return {
        "total_orders": sum(by_status.values()),
        "revenue": int(revenue),
        "customers": db.scalar(select(func.count()).select_from(User).where(User.role == "customer")),
        "restaurants": db.scalar(select(func.count()).select_from(Restaurant)),
        "dishes": db.scalar(select(func.count()).select_from(Dish)),
        "pending_orders": sum(by_status.get(s, 0) for s in PENDING),
        "completed_orders": delivered,
        "cancelled_orders": by_status.get("CANCELLED", 0),
        "orders_by_status": {s: by_status.get(s, 0) for s in STATUSES},
        "average_order_value": round(revenue / max(sum(by_status.values()) - by_status.get("CANCELLED", 0), 1)),
        "recent_orders": [order_row(o, u, r) for o, u, r in recent],
    }


def _buckets(period: str) -> list[tuple[date, str]]:
    today = _local(_now()).date()
    if period == "daily":
        days = [today - timedelta(days=i) for i in range(29, -1, -1)]
        return [(d, d.strftime("%d %b")) for d in days]
    if period == "weekly":
        monday = today - timedelta(days=today.weekday())
        weeks = [monday - timedelta(weeks=i) for i in range(11, -1, -1)]
        return [(d, d.strftime("%d %b")) for d in weeks]
    if period == "monthly":
        out, y, m = [], today.year, today.month
        for _ in range(12):
            out.append(date(y, m, 1))
            m, y = (12, y - 1) if m == 1 else (m - 1, y)
        return [(d, d.strftime("%b %Y")) for d in reversed(out)]
    raise DomainError("VALIDATION", "period must be daily, weekly or monthly.")


def _bucket_of(period: str, d: date) -> date:
    if period == "daily":
        return d
    if period == "weekly":
        return d - timedelta(days=d.weekday())
    return date(d.year, d.month, 1)


def analytics(db: Session, period: str) -> dict:
    _sync_all(db)
    buckets = _buckets(period)
    start = buckets[0][0]
    revenue, orders, new_customers = defaultdict(int), defaultdict(int), defaultdict(int)
    first = datetime(start.year, start.month, start.day, tzinfo=_tz()).astimezone(timezone.utc)
    for created, total, status in db.execute(select(Order.created_at, Order.total, Order.status).where(Order.created_at >= first)):
        key = _bucket_of(period, _local(created).date())
        orders[key] += 1
        if status != "CANCELLED":
            revenue[key] += total
    base_customers = db.scalar(select(func.count()).select_from(User).where(User.role == "customer", User.created_at < first)) or 0
    for (created,) in db.execute(select(User.created_at).where(User.role == "customer", User.created_at >= first)):
        new_customers[_bucket_of(period, _local(created).date())] += 1
    running, growth = base_customers, []
    for d, _ in buckets:
        running += new_customers[d]
        growth.append(running)

    items, per_restaurant = Counter(), defaultdict(lambda: {"orders": 0, "revenue": 0})
    for rid, total, lines in db.execute(select(Order.restaurant_id, Order.total, Order.items).where(Order.status != "CANCELLED")):
        per_restaurant[rid]["orders"] += 1
        per_restaurant[rid]["revenue"] += total
        for line in lines or []:
            items[(line.get("dish_id"), line.get("name"))] += int(line.get("quantity", 0))
    names = dict(db.execute(select(Restaurant.id, Restaurant.name)).all())
    top = sorted(per_restaurant.items(), key=lambda kv: (-kv[1]["revenue"], kv[0]))[:5]
    return {
        "period": period,
        "labels": [label for _, label in buckets],
        "revenue": [revenue[d] for d, _ in buckets],
        "orders": [orders[d] for d, _ in buckets],
        "new_customers": [new_customers[d] for d, _ in buckets],
        "customer_growth": growth,
        "popular_items": [{"dish_id": k[0], "name": k[1], "quantity": q} for k, q in
                          sorted(items.items(), key=lambda kv: (-kv[1], str(kv[0][1])))[:8]],
        "top_restaurants": [{"restaurant_id": rid, "name": names.get(rid, rid), **v} for rid, v in top],
    }


# ---------- customers ----------
def _customer_stats(db: Session) -> dict:
    return {uid: (n, int(s)) for uid, n, s in db.execute(
        select(Order.user_id, func.count(), func.coalesce(func.sum(Order.total), 0)).where(Order.status != "CANCELLED")
        .group_by(Order.user_id))}


def customer_row(u: User, stats: dict) -> dict:
    n, spent = stats.get(u.id, (0, 0))
    return {"id": u.id, "full_name": u.full_name, "email": u.email, "city": u.city, "is_active": u.is_active,
            "created_at": u.created_at, "order_count": n, "total_spent": spent}


def list_customers(db: Session, q: str | None, limit: int, offset: int) -> dict:
    stmt = select(User).where(User.role == "customer")
    if q:
        pat = f"%{like_escape(q.strip())}%"
        stmt = stmt.where(or_(User.email.ilike(pat, escape="\\"), User.full_name.ilike(pat, escape="\\"),
                              User.city.ilike(pat, escape="\\")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    stats = _customer_stats(db)
    users = db.scalars(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset)).all()
    return {"total": total, "items": [customer_row(u, stats) for u in users]}


def _customer(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if not user or user.role != "customer":
        raise DomainError("NOT_FOUND", "Customer not found.")
    return user


def customer_detail(db: Session, user_id: str) -> dict:
    _sync_all(db)
    user = _customer(db, user_id)
    rows = db.execute(select(Order, Restaurant).join(Restaurant, Restaurant.id == Order.restaurant_id)
                      .where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(100)).all()
    detail = customer_row(user, _customer_stats(db))
    detail.update(address=user.address, diet=user.diet, allergens=user.allergens, default_budget=user.default_budget,
                  orders=[order_row(o, user, r) for o, r in rows])
    return detail


def set_customer_active(db: Session, user_id: str, active: bool) -> dict:
    user = _customer(db, user_id)
    user.is_active = active
    if not active:  # cut off live access immediately
        for row in db.scalars(select(McpToken).where(McpToken.user_id == user.id, McpToken.revoked_at.is_(None))):
            row.revoked_at = _now()
    db.flush()
    return customer_row(user, _customer_stats(db))


# ---------- restaurants ----------
def restaurant_row(r: Restaurant, dish_count: int) -> dict:
    return {"id": r.id, "name": r.name, "city": r.city, "cuisine": r.cuisine, "description": r.description,
            "lat": r.lat, "lng": r.lng, "rating": r.rating, "open_hours": r.open_hours, "is_open": r.is_open,
            "price_band": r.price_band, "dish_count": dish_count}


def _dish_counts(db: Session) -> dict:
    return dict(db.execute(select(Dish.restaurant_id, func.count()).group_by(Dish.restaurant_id)).all())


def list_restaurants(db: Session, q: str | None, city: str | None, limit: int, offset: int) -> dict:
    stmt = select(Restaurant)
    if city:
        stmt = stmt.where(Restaurant.city == city)
    if q:
        pat = f"%{like_escape(q.strip())}%"
        stmt = stmt.where(or_(Restaurant.name.ilike(pat, escape="\\"), Restaurant.cuisine.ilike(pat, escape="\\"),
                              Restaurant.id.ilike(pat, escape="\\")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    counts = _dish_counts(db)
    rows = db.scalars(stmt.order_by(Restaurant.id).limit(limit).offset(offset)).all()
    return {"total": total, "items": [restaurant_row(r, counts.get(r.id, 0)) for r in rows]}


def _restaurant(db: Session, rid: str) -> Restaurant:
    r = db.get(Restaurant, rid)
    if not r:
        raise DomainError("NOT_FOUND", f"Restaurant {rid} was not found.")
    return r


def _next_id(db: Session, model, prefix: str, width: int) -> str:
    best = 0
    for (value,) in db.execute(select(model.id)):
        m = re.fullmatch(rf"{prefix}(\d+)", value)
        if m:
            best = max(best, int(m.group(1)))
    return f"{prefix}{best + 1:0{width}d}"


def create_restaurant(db: Session, data: RestaurantIn) -> dict:
    values = data.model_dump()
    r = Restaurant(id=_next_id(db, Restaurant, "R", 3), **values)
    db.add(r)
    db.flush()
    return restaurant_row(r, 0)


def update_restaurant(db: Session, rid: str, data: RestaurantPatch) -> dict:
    r = _restaurant(db, rid)
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is None:
            raise DomainError("VALIDATION", f"{key} cannot be empty.")
        setattr(r, key, value)
    db.flush()
    return restaurant_row(r, _dish_counts(db).get(r.id, 0))


def delete_restaurant(db: Session, rid: str) -> None:
    r = _restaurant(db, rid)
    if db.scalar(select(func.count()).select_from(Order).where(Order.restaurant_id == rid)):
        raise DomainError("CONFLICT", "This restaurant has orders and cannot be deleted. Mark it closed instead.")
    db.execute(delete(CartItem).where(CartItem.dish_id.in_(select(Dish.id).where(Dish.restaurant_id == rid))))
    for cart in db.scalars(select(Cart).where(Cart.restaurant_id == rid)):
        cart.restaurant_id = None
        cart.version += 1
    db.execute(delete(Dish).where(Dish.restaurant_id == rid))
    db.delete(r)
    db.flush()


# ---------- dishes ----------
def dish_row(d: Dish, restaurant_name: str | None = None, cuisine: str | None = None) -> dict:
    return {"id": d.id, "restaurant_id": d.restaurant_id, "restaurant_name": restaurant_name, "category": cuisine,
            "name": d.name, "veg_type": d.veg_type, "jain_friendly": d.jain_friendly, "spice_level": d.spice_level,
            "allergens": d.allergens, "price": d.price, "prep_minutes": d.prep_minutes, "rating": d.rating,
            "is_available": d.is_available, "image_url": d.image_url}


def list_dishes(db: Session, q: str | None, restaurant_id: str | None, available: bool | None, limit: int, offset: int) -> dict:
    stmt = select(Dish, Restaurant).join(Restaurant, Restaurant.id == Dish.restaurant_id)
    if restaurant_id:
        stmt = stmt.where(Dish.restaurant_id == restaurant_id)
    if available is not None:
        stmt = stmt.where(Dish.is_available.is_(available))
    if q:
        pat = f"%{like_escape(q.strip())}%"
        stmt = stmt.where(or_(Dish.name.ilike(pat, escape="\\"), Restaurant.name.ilike(pat, escape="\\"),
                              Restaurant.cuisine.ilike(pat, escape="\\"), Dish.id.ilike(pat, escape="\\")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(Dish.id).limit(limit).offset(offset)).all()
    return {"total": total, "items": [dish_row(d, r.name, r.cuisine) for d, r in rows]}


def _dish(db: Session, did: str) -> Dish:
    d = db.get(Dish, did)
    if not d:
        raise DomainError("NOT_FOUND", f"Dish {did} was not found.")
    return d


def create_dish(db: Session, data: DishIn) -> dict:
    r = _restaurant(db, data.restaurant_id)
    values = data.model_dump()
    d = Dish(id=_next_id(db, Dish, "D", 4), **values)
    db.add(d)
    db.flush()
    return dish_row(d, r.name, r.cuisine)


def update_dish(db: Session, did: str, data: DishPatch) -> dict:
    d = _dish(db, did)
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is None and key not in ("image_url", "allergens"):
            raise DomainError("VALIDATION", f"{key} cannot be empty.")
        setattr(d, key, value)
    db.flush()
    r = db.get(Restaurant, d.restaurant_id)
    return dish_row(d, r.name, r.cuisine)


def delete_dish(db: Session, did: str) -> None:
    d = _dish(db, did)
    db.execute(delete(CartItem).where(CartItem.dish_id == did))
    db.delete(d)
    db.flush()


# ---------- MCP tokens ----------
def token_status(row: McpToken) -> str:
    if row.revoked_at:
        return "revoked"
    return "expired" if row.expires_at <= _now() else "active"


def token_row(row: McpToken, owner: User | None) -> dict:
    return {"id": row.id, "label": row.label, "user_id": row.user_id,
            "account_email": owner.email if owner else None, "account_name": owner.full_name if owner else None,
            "status": token_status(row), "created_at": row.created_at, "expires_at": row.expires_at,
            "revoked_at": row.revoked_at, "last_used_at": row.last_used_at, "use_count": row.use_count}


def list_tokens(db: Session) -> list[dict]:
    rows = db.execute(select(McpToken, User).join(User, User.id == McpToken.user_id)
                      .order_by(McpToken.created_at.desc())).all()
    return [token_row(t, u) for t, u in rows]


def create_token(db: Session, admin: User, user_id: str, label: str, days: int | None) -> dict:
    s = get_settings()
    owner = _customer(db, user_id)
    if not owner.is_active:
        raise DomainError("CONFLICT", "This account is disabled.")
    days = days or s.mcp_token_default_days
    if days > s.mcp_token_max_days:
        raise DomainError("VALIDATION", f"Tokens can last at most {s.mcp_token_max_days} days.")
    active = db.scalar(select(func.count()).select_from(McpToken).where(
        McpToken.user_id == owner.id, McpToken.revoked_at.is_(None), McpToken.expires_at > _now()))
    if active >= s.mcp_tokens_per_user:
        raise DomainError("CONFLICT", f"This account already has {s.mcp_tokens_per_user} active tokens. Revoke one first.")
    now, jti = _now(), str(uuid.uuid4())
    # The JWT is valid for the maximum span; the database row is the authority on expiry, so it can be shortened or extended.
    token = security.create_token(owner.id, kind="mcp", ttl=timedelta(days=s.mcp_token_max_days), jti=jti)
    row = McpToken(id=jti, user_id=owner.id, label=label, created_at=now, expires_at=now + timedelta(days=days),
                   token_hash=security.token_digest(token), created_by=admin.id)
    db.add(row)
    db.flush()
    return {**token_row(row, owner), "token": token}  # the only time the secret is ever returned


def _token(db: Session, token_id: str) -> McpToken:
    row = db.get(McpToken, token_id)
    if not row:
        raise DomainError("NOT_FOUND", "Token not found.")
    return row


def set_token_expiry(db: Session, token_id: str, days: int) -> dict:
    s = get_settings()
    row = _token(db, token_id)
    if row.revoked_at:
        raise DomainError("CONFLICT", "A revoked token cannot be changed.")
    new = _now() + timedelta(days=days)
    if new > row.created_at + timedelta(days=s.mcp_token_max_days):
        raise DomainError("VALIDATION", f"A token cannot live longer than {s.mcp_token_max_days} days in total.")
    row.expires_at = new
    db.flush()
    return token_row(row, db.get(User, row.user_id))


def revoke_token(db: Session, token_id: str) -> dict:
    row = _token(db, token_id)
    if not row.revoked_at:
        row.revoked_at = _now()
    db.flush()
    return token_row(row, db.get(User, row.user_id))


def mcp_info(db: Session, base_url: str) -> dict:
    s = get_settings()
    configured = (s.public_base_url or "").rstrip("/")
    address = f"{configured or base_url.rstrip('/')}/mcp"
    rows = db.scalars(select(McpToken)).all()
    status = Counter(token_status(r) for r in rows)
    return {"address": address, "transport": "Streamable HTTP", "address_is_configured": bool(configured),
            "tools": ["search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order",
                      "track_order", "cancel_order"],
            "default_days": s.mcp_token_default_days, "max_days": s.mcp_token_max_days,
            "tokens_total": len(rows), "tokens_active": status["active"], "tokens_revoked": status["revoked"],
            "tokens_expired": status["expired"], "total_calls": sum(r.use_count for r in rows)}


def system_info(db: Session) -> dict:
    s = get_settings()
    return {"environment": s.environment, "planner": "LLM (OpenAI-compatible)" if s.llm_enabled else "Rule-based",
            "llm_model": s.llm_model if s.llm_enabled else None, "timezone": s.timezone,
            "order_step_seconds": s.order_step_seconds, "delivery_fee": s.delivery_fee,
            "high_value_threshold": s.high_value_threshold, "admin_session_minutes": s.admin_session_minutes,
            "customers": db.scalar(select(func.count()).select_from(User).where(User.role == "customer")),
            "admins": db.scalar(select(func.count()).select_from(User).where(User.role == "admin")),
            "version": "1.1.0"}
