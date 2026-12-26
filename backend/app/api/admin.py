"""Administrator API. Every route except login depends on `admin_user`, which checks the role in the database."""
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from backend.app.auth import security
from backend.app.auth.deps import admin_user, token_from_header
from backend.app.config import get_settings
from backend.app.database.session import get_db
from backend.app.models import User
from backend.app.schemas.admin import (ActiveIn, AdminLoginIn, AdminOut, AdminTokenOut, DishIn, DishPatch, McpTokenIn,
                                       McpTokenPatch, OrderStatusIn, PasswordChangeIn, RestaurantIn, RestaurantPatch)
from backend.app.services import admin as svc
from backend.app.services import ratelimit, users
from backend.app.services.errors import DomainError

router = APIRouter(prefix="/api/admin", tags=["admin"])
Db = Depends(get_db, scope="function")
Page = {"limit": Query(50, ge=1, le=200), "offset": Query(0, ge=0)}


@router.post("/login", response_model=AdminTokenOut)
def login(data: AdminLoginIn, request: Request, db: Session = Db):
    ratelimit.check(f"admin-login:{ratelimit.client_ip(request)}", get_settings().rate_limit_admin_login_per_min)
    ratelimit.check(f"admin-login-user:{data.email.lower()}", get_settings().rate_limit_admin_login_per_min * 2)
    admin = users.admin_login(db, data.email, data.password)
    return AdminTokenOut(token=security.create_token(admin.id, kind="admin"), admin=AdminOut.model_validate(admin))


@router.post("/logout", status_code=204)
def logout(token: str = Depends(token_from_header), admin: User = Depends(admin_user), db: Session = Db):
    security.revoke(db, security.decode_token(token))


@router.get("/me", response_model=AdminOut)
def me(admin: User = Depends(admin_user)):
    return admin


@router.post("/password", status_code=204)
def change_password(data: PasswordChangeIn, admin: User = Depends(admin_user), db: Session = Db):
    if not security.verify_password(admin.password_hash, data.current_password):
        raise DomainError("VALIDATION", "Current password is wrong.")
    admin.password_hash = security.hash_password(data.new_password)


@router.get("/overview")
def overview(admin: User = Depends(admin_user), db: Session = Db):
    return svc.overview(db)


@router.get("/analytics")
def analytics(period: str = "daily", admin: User = Depends(admin_user), db: Session = Db):
    return svc.analytics(db, period)


# orders
@router.get("/orders")
def orders(q: str | None = None, status: str | None = None, customer: str | None = None,
           date_from: str | None = None, date_to: str | None = None, limit: int = Page["limit"],
           offset: int = Page["offset"], admin: User = Depends(admin_user), db: Session = Db):
    return svc.list_orders(db, q=q, status=status, customer=customer, date_from=date_from, date_to=date_to,
                           limit=limit, offset=offset)


@router.get("/orders/{order_id}")
def order(order_id: str, admin: User = Depends(admin_user), db: Session = Db):
    return svc.order_detail(db, order_id)


@router.patch("/orders/{order_id}/status")
def order_status(order_id: str, data: OrderStatusIn, admin: User = Depends(admin_user), db: Session = Db):
    return svc.set_order_status(db, order_id, data.status)


@router.post("/orders/{order_id}/cancel")
def order_cancel(order_id: str, admin: User = Depends(admin_user), db: Session = Db):
    return svc.cancel_order(db, order_id)


# customers
@router.get("/customers")
def customers(q: str | None = None, limit: int = Page["limit"], offset: int = Page["offset"],
              admin: User = Depends(admin_user), db: Session = Db):
    return svc.list_customers(db, q, limit, offset)


@router.get("/customers/{user_id}")
def customer(user_id: str, admin: User = Depends(admin_user), db: Session = Db):
    return svc.customer_detail(db, user_id)


@router.patch("/customers/{user_id}")
def customer_active(user_id: str, data: ActiveIn, admin: User = Depends(admin_user), db: Session = Db):
    return svc.set_customer_active(db, user_id, data.is_active)


# restaurants
@router.get("/restaurants")
def restaurants(q: str | None = None, city: str | None = None, limit: int = Page["limit"],
                offset: int = Page["offset"], admin: User = Depends(admin_user), db: Session = Db):
    return svc.list_restaurants(db, q, city, limit, offset)


@router.post("/restaurants", status_code=201)
def restaurant_create(data: RestaurantIn, admin: User = Depends(admin_user), db: Session = Db):
    return svc.create_restaurant(db, data)


@router.patch("/restaurants/{rid}")
def restaurant_update(rid: str, data: RestaurantPatch, admin: User = Depends(admin_user), db: Session = Db):
    return svc.update_restaurant(db, rid, data)


@router.delete("/restaurants/{rid}", status_code=204)
def restaurant_delete(rid: str, admin: User = Depends(admin_user), db: Session = Db):
    svc.delete_restaurant(db, rid)


# dishes
@router.get("/dishes")
def dishes(q: str | None = None, restaurant_id: str | None = None, available: bool | None = None,
           limit: int = Page["limit"], offset: int = Page["offset"], admin: User = Depends(admin_user), db: Session = Db):
    return svc.list_dishes(db, q, restaurant_id, available, limit, offset)


@router.post("/dishes", status_code=201)
def dish_create(data: DishIn, admin: User = Depends(admin_user), db: Session = Db):
    return svc.create_dish(db, data)


@router.patch("/dishes/{did}")
def dish_update(did: str, data: DishPatch, admin: User = Depends(admin_user), db: Session = Db):
    return svc.update_dish(db, did, data)


@router.delete("/dishes/{did}", status_code=204)
def dish_delete(did: str, admin: User = Depends(admin_user), db: Session = Db):
    svc.delete_dish(db, did)


# MCP management
@router.get("/mcp")
def mcp(request: Request, admin: User = Depends(admin_user), db: Session = Db):
    return {**svc.mcp_info(db, str(request.base_url)), "tokens": svc.list_tokens(db)}


@router.post("/mcp/tokens", status_code=201)
def mcp_create(data: McpTokenIn, admin: User = Depends(admin_user), db: Session = Db):
    return svc.create_token(db, admin, data.user_id, data.label, data.expires_in_days)


@router.patch("/mcp/tokens/{token_id}")
def mcp_expiry(token_id: str, data: McpTokenPatch, admin: User = Depends(admin_user), db: Session = Db):
    return svc.set_token_expiry(db, token_id, data.expires_in_days)


@router.delete("/mcp/tokens/{token_id}")
def mcp_revoke(token_id: str, admin: User = Depends(admin_user), db: Session = Db):
    return svc.revoke_token(db, token_id)


@router.get("/settings")
def settings(admin: User = Depends(admin_user), db: Session = Db):
    return svc.system_info(db)
