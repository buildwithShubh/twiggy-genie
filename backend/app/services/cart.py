"""Cart mutations. The backend re-checks every rule; clients are never trusted."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import Cart, CartItem, Dish, User
from backend.app.schemas.commerce import CartLine, CartOut
from backend.app.services import catalog, geo, safety
from backend.app.services.errors import DomainError

MAX_QUANTITY = 20


def lock_cart(db: Session, user: User) -> Cart:
    """Get-or-create the user's cart and lock its row until the transaction ends."""
    db.execute(insert(Cart).values(user_id=user.id, version=0, extra_allergens=[]).on_conflict_do_nothing())
    return db.scalars(select(Cart).where(Cart.user_id == user.id).with_for_update()
                      .execution_options(populate_existing=True)).one()


def restrictions(user: User, cart: Cart) -> tuple[str, list[str], int | None]:
    diet = safety.stricter_diet(user.diet, cart.diet_override)
    allergens = safety.normalize_allergens([*user.allergens, *cart.extra_allergens])
    limits = [v for v in (user.default_budget, cart.budget_limit) if v]
    return diet, allergens, min(limits, default=None)


def view(db: Session, user: User, cart: Cart) -> CartOut:
    db.flush()
    db.refresh(cart, ["items"])
    diet, allergens, limit = restrictions(user, cart)
    lines, issues, warnings, prep = [], [], [], 0
    restaurant = None
    for item in cart.items:
        dish = item.dish
        restaurant = dish.restaurant
        prep = max(prep, dish.prep_minutes)
        lines.append(CartLine(dish_id=dish.id, name=dish.name, veg_type=dish.veg_type, unit_price=dish.price,
                              quantity=item.quantity, line_total=dish.price * item.quantity))
        if not dish.is_available:
            issues.append(f"{dish.name} is currently unavailable.")
        issues += safety.violations(dish, diet, allergens)
    if restaurant:
        if problem := catalog.restaurant_accepting_orders(restaurant):
            issues.append(problem)
        if note := geo.delivery_note(user, restaurant):
            warnings.append(note)
    subtotal = sum(line.line_total for line in lines)
    fee = get_settings().delivery_fee if lines else 0
    total = subtotal + fee
    return CartOut(
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        items=lines, subtotal=subtotal, delivery_fee=fee, total=total,
        eta_minutes=geo.eta_minutes(prep, restaurant, geo.user_location(user)) if restaurant else None,
        budget_limit=limit, over_budget=limit is not None and total > limit,
        high_value=total > get_settings().high_value_threshold, issues=issues, warnings=warnings,
        version=cart.version)


def view_cart(db: Session, user: User) -> CartOut:
    return view(db, user, lock_cart(db, user))


def _reset(cart: Cart) -> None:
    cart.restaurant_id, cart.extra_allergens, cart.diet_override, cart.budget_limit = None, [], None, None


def clear(db: Session, user: User) -> CartOut:
    cart = lock_cart(db, user)
    cart.items.clear()
    _reset(cart)
    cart.version += 1
    return view(db, user, cart)


def add_to_cart(
    db: Session, user: User, dish_id: str, quantity: int = 1, *, mode: str = "add",
    replace_cart: bool = False, allow_over_budget: bool = False,
    exclude_allergens: list[str] | None = None, diet: str | None = None, max_total: int | None = None,
) -> CartOut:
    """mode='add' increases quantity; mode='set' replaces it, and 0 removes the dish."""
    if mode not in ("add", "set"):
        raise DomainError("INVALID_INPUT", "mode must be 'add' or 'set'.")
    if quantity < (1 if mode == "add" else 0) or quantity > MAX_QUANTITY:
        raise DomainError("INVALID_QUANTITY", f"Quantity must be between 1 and {MAX_QUANTITY}.")
    if max_total is not None and max_total <= 0:
        raise DomainError("INVALID_INPUT", "max_total must be positive.")

    cart = lock_cart(db, user)
    dish = db.get(Dish, dish_id.strip().upper())
    if not dish:
        raise DomainError("NOT_FOUND", f"Dish {dish_id} does not exist.")
    existing = next((i for i in cart.items if i.dish_id == dish.id), None)

    if mode == "set" and quantity == 0:  # removal is always allowed
        if not existing:
            raise DomainError("NOT_IN_CART", f"{dish.name} is not in your cart.")
        cart.items.remove(existing)
        if not cart.items:
            _reset(cart)
        cart.version += 1
        return view(db, user, cart)

    # Restrictions stated with this request are remembered and only ever tighten.
    if exclude_allergens:
        cart.extra_allergens = safety.normalize_allergens([*cart.extra_allergens, *exclude_allergens])
    if diet:
        cart.diet_override = safety.stricter_diet(cart.diet_override or "nonveg", safety.normalize_diet(diet))
    if max_total:
        cart.budget_limit = max_total
    effective_diet, allergens, limit = restrictions(user, cart)

    if problem := catalog.restaurant_accepting_orders(dish.restaurant):
        raise DomainError("RESTAURANT_CLOSED", problem)
    if not dish.is_available:
        raise DomainError("DISH_UNAVAILABLE", f"{dish.name} is currently unavailable.")
    if reasons := safety.violations(dish, effective_diet, allergens):
        raise DomainError("UNSAFE_DISH", "; ".join(reasons) + ".", {"reasons": reasons})

    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id and cart.items:
        if not replace_cart:
            raise DomainError("DIFFERENT_RESTAURANT", "Your cart has items from another restaurant. "
                              "Retry with replace_cart=true to start a new cart.")
        cart.items.clear()
        existing = None
        db.flush()

    new_quantity = quantity if mode == "set" or not existing else existing.quantity + quantity
    if new_quantity > MAX_QUANTITY:
        raise DomainError("INVALID_QUANTITY", f"At most {MAX_QUANTITY} of one dish per order.")
    others = sum(i.dish.price * i.quantity for i in cart.items if i.dish_id != dish.id)
    total = others + dish.price * new_quantity + get_settings().delivery_fee
    if limit is not None and total > limit and not allow_over_budget:
        raise DomainError("BUDGET_EXCEEDED", f"This would make the total ₹{total}, over your ₹{limit} budget. "
                          "Ask the user for permission, then retry with allow_over_budget=true.",
                          {"total": total, "budget": limit})

    if existing:
        existing.quantity = new_quantity
    else:
        cart.items.append(CartItem(user_id=user.id, dish_id=dish.id, quantity=new_quantity))
    cart.restaurant_id = dish.restaurant_id
    cart.version += 1
    return view(db, user, cart)
