"""Restaurant search and menu reads."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.config import get_settings
from backend.app.models import Dish, Restaurant, User
from backend.app.schemas.commerce import DishOut, MenuResult, RestaurantOut, SearchResult
from backend.app.services import geo, safety, taxonomy
from backend.app.services.errors import DomainError
from backend.app.services.sanitize import clean_text


def like_escape(value: str) -> str:
    """Make %, _ and \\ in user input match literally inside ILIKE."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class Filters:
    """Effective restrictions: the user's profile, only ever tightened by request filters."""

    def __init__(self, user: User, diet: str | None = None, exclude_allergens: list[str] | None = None):
        self.diet = safety.stricter_diet(user.diet, safety.normalize_diet(diet) if diet else None)
        self.allergens = safety.normalize_allergens([*user.allergens, *(exclude_allergens or [])])


def dish_out(dish: Dish, filters: Filters, location) -> DishOut:
    reasons = safety.violations(dish, filters.diet, filters.allergens)
    name, _ = clean_text(dish.name)  # dish text is untrusted too
    return DishOut(
        dish_id=dish.id, restaurant_id=dish.restaurant_id, name=name or dish.id, veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly, spice_level=dish.spice_level, allergens=dish.allergens,
        price=dish.price, prep_minutes=dish.prep_minutes, rating=dish.rating,
        is_available=dish.is_available, image_url=dish.image_url, eta_minutes=geo.eta_minutes(dish.prep_minutes, dish.restaurant, location),
        safe_for_you=not reasons, unsafe_reasons=reasons)


def restaurant_out(r: Restaurant, dishes: list[DishOut], top: int = 0) -> RestaurantOut:
    description, flagged = clean_text(r.description)
    etas = [d.eta_minutes for d in dishes if d.eta_minutes is not None]
    return RestaurantOut(
        restaurant_id=r.id, name=r.name, city=r.city, cuisine=r.cuisine, rating=r.rating,
        price_band=r.price_band, open_hours=r.open_hours, is_open=r.is_open, description=description,
        description_flagged=flagged, min_eta_minutes=min(etas, default=None),
        matching_dish_count=len(dishes), top_dishes=dishes[:top])


def dish_matches(d: DishOut, *, query: str | None, category: str | None, max_price: int | None,
                 min_spice: int | None, max_spice: int | None, veg_type: str | None,
                 max_eta: int | None) -> bool:
    return not (
        (query and not all(w in d.name.lower() for w in query.lower().split()))
        or (category and not taxonomy.matches(category, d.name))
        or (max_price is not None and d.price > max_price)
        or (min_spice is not None and d.spice_level < min_spice)
        or (max_spice is not None and d.spice_level > max_spice)
        or (veg_type and d.veg_type != veg_type)
        or (max_eta is not None and (d.eta_minutes is None or d.eta_minutes > max_eta)))


def search_restaurants(
    db: Session, user: User, *, city: str | None = None, cuisine: str | None = None,
    restaurant_name: str | None = None, query: str | None = None, category: str | None = None,
    diet: str | None = None, veg_type: str | None = None, max_price: int | None = None,
    min_rating: float | None = None, max_eta_minutes: int | None = None, min_spice: int | None = None,
    max_spice: int | None = None, exclude_allergens: list[str] | None = None,
    include_closed: bool = False, limit: int = 10,
) -> SearchResult:
    filters = Filters(user, diet, exclude_allergens)
    wanted_city = geo.city_key(city or user.city)
    city_clause = Restaurant.city.ilike(like_escape(wanted_city), escape="\\")
    served = wanted_city in geo.CITY_CENTRES or db.scalar(select(Restaurant.id).where(city_clause).limit(1)) is not None
    stmt = select(Restaurant).options(selectinload(Restaurant.dishes))
    if served:
        stmt = stmt.where(city_clause)
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{like_escape(cuisine.strip())}%", escape="\\"))
    if restaurant_name:
        stmt = stmt.where(Restaurant.name.ilike(like_escape(restaurant_name.strip()), escape="\\"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if not include_closed:
        stmt = stmt.where(Restaurant.is_open.is_(True))

    location = geo.user_location(user, wanted_city)
    needs_dish = any(v is not None for v in (query, category, veg_type, max_price, max_eta_minutes, min_spice, max_spice))
    results: list[RestaurantOut] = []
    for restaurant in db.scalars(stmt):
        dishes = [dish_out(d, filters, location) for d in restaurant.dishes if d.is_available]
        dishes = [d for d in dishes if d.safe_for_you and dish_matches(
            d, query=query, category=category, max_price=max_price, min_spice=min_spice,
            max_spice=max_spice, veg_type=veg_type, max_eta=max_eta_minutes)]
        if needs_dish and not dishes:
            continue
        dishes.sort(key=lambda d: (-d.rating, d.price, d.dish_id))
        results.append(restaurant_out(restaurant, dishes, top=5))
    results.sort(key=lambda r: (-r.rating, r.min_eta_minutes or 10**6, r.restaurant_id))

    note = None
    if not served:
        note = (f"'{city or user.city}' is not a city we deliver in, so these results "
                "cover all cities and delivery times are unavailable.")
    return SearchResult(city=city or user.city, total_matches=len(results), restaurants=results[:limit], note=note)


def get_restaurant(db: Session, restaurant_id: str) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id.strip().upper())
    if not restaurant:
        raise DomainError("NOT_FOUND", f"Restaurant {restaurant_id} does not exist.")
    return restaurant


def get_menu(
    db: Session, user: User, restaurant_id: str, *, diet: str | None = None,
    exclude_allergens: list[str] | None = None, safe_only: bool = False, query: str | None = None,
    category: str | None = None, max_price: int | None = None, min_spice: int | None = None,
    max_spice: int | None = None,
) -> MenuResult:
    filters = Filters(user, diet, exclude_allergens)
    restaurant = get_restaurant(db, restaurant_id)
    location = geo.user_location(user)
    everything = [dish_out(d, filters, location) for d in restaurant.dishes]
    dishes = [d for d in everything if (d.safe_for_you or not safe_only) and dish_matches(
        d, query=query, category=category, max_price=max_price, min_spice=min_spice,
        max_spice=max_spice, veg_type=None, max_eta=None)]
    return MenuResult(restaurant=restaurant_out(restaurant, everything), dishes=dishes)


def get_dish(db: Session, user: User, dish_id: str) -> DishOut:
    dish = db.get(Dish, dish_id.strip().upper())
    if not dish:
        raise DomainError("NOT_FOUND", f"Dish {dish_id} does not exist.")
    return dish_out(dish, Filters(user), geo.user_location(user))


def restaurant_accepting_orders(restaurant: Restaurant) -> str | None:
    if not restaurant.is_open:
        return f"{restaurant.name} is closed and is not accepting orders."
    if get_settings().enforce_open_hours and not geo.within_open_hours(restaurant.open_hours):
        return f"{restaurant.name} only takes orders between {restaurant.open_hours}."
    return None
