"""Public, read-only browse data for the home page and city pickers. No personal data, no ordering."""
import hashlib
from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models import Dish, Restaurant
from backend.app.services import geo
from backend.app.services.catalog import like_escape
from backend.app.services.sanitize import clean_text

router = APIRouter(prefix="/api", tags=["public"])


class CityOut(BaseModel):
    city: str
    restaurants: int
    open_restaurants: int


class CategoryOut(BaseModel):
    name: str
    restaurants: int
    sample_dish: str | None


class ShowcaseDish(BaseModel):
    dish_id: str
    name: str
    price: int
    rating: float
    veg_type: str
    spice_level: int
    allergens: list[str] | None
    image_url: str | None = None
    restaurant_id: str
    restaurant_name: str
    cuisine: str
    city: str


class ShowcaseRestaurant(BaseModel):
    restaurant_id: str
    name: str
    cuisine: str
    city: str
    rating: float
    open_hours: str
    sample_dish: str | None


class Showcase(BaseModel):
    city: str | None
    stats: dict[str, int]
    categories: list[CategoryOut]
    trending: list[ShowcaseDish]
    top_restaurants: list[ShowcaseRestaurant]
    specials: list[ShowcaseDish]


@router.get("/cities", response_model=list[CityOut])
def cities(db: Session = Depends(get_db, scope="function")):
    """Cities that currently have at least one open restaurant, straight from the database."""
    rows = db.execute(
        select(Restaurant.city, func.count(), func.count().filter(Restaurant.is_open.is_(True)))
        .group_by(Restaurant.city).order_by(Restaurant.city))
    return [CityOut(city=c, restaurants=t, open_restaurants=o) for c, t, o in rows if o > 0]


def _base(name: str) -> str:
    return name.split(" (")[0].strip().lower()


def _dish(d: Dish) -> ShowcaseDish:
    name, _ = clean_text(d.name)
    r = d.restaurant
    return ShowcaseDish(dish_id=d.id, name=name or d.id, price=d.price, rating=d.rating, veg_type=d.veg_type,
                        spice_level=d.spice_level, allergens=d.allergens, image_url=d.image_url, restaurant_id=r.id,
                        restaurant_name=clean_text(r.name)[0] or r.id, cuisine=r.cuisine, city=r.city)


def _distinct(dishes, limit: int) -> list[Dish]:
    """One entry per base dish name so the page shows variety (and one image per card)."""
    seen, out = set(), []
    for d in dishes:
        key = _base(d.name)
        if key not in seen:
            seen.add(key)
            out.append(d)
        if len(out) == limit:
            break
    return out


@router.get("/showcase", response_model=Showcase)
def showcase(city: str | None = Query(None, max_length=60), db: Session = Depends(get_db, scope="function")):
    stmt = select(Dish).join(Restaurant).where(Dish.is_available.is_(True), Restaurant.is_open.is_(True))
    rest_stmt = select(Restaurant).where(Restaurant.is_open.is_(True))
    if city:
        clause = Restaurant.city.ilike(like_escape(geo.city_key(city)), escape="\\")
        stmt, rest_stmt = stmt.where(clause), rest_stmt.where(clause)
    dishes = list(db.scalars(stmt.order_by(Dish.rating.desc(), Dish.price, Dish.id)))
    restaurants = list(db.scalars(rest_stmt.order_by(Restaurant.rating.desc(), Restaurant.id)))

    by_cuisine: dict[str, list[Dish]] = {}
    for d in dishes:
        by_cuisine.setdefault(d.restaurant.cuisine, []).append(d)
    cats = [CategoryOut(name=c, restaurants=sum(r.cuisine == c for r in restaurants),
                        sample_dish=clean_text(ds[0].name)[0] or None)
            for c, ds in sorted(by_cuisine.items(), key=lambda kv: -len(kv[1]))]

    best = {}
    for d in dishes:
        best.setdefault(d.restaurant_id, d)
    top = [ShowcaseRestaurant(restaurant_id=r.id, name=clean_text(r.name)[0] or r.id, cuisine=r.cuisine, city=r.city,
                              rating=r.rating, open_hours=r.open_hours,
                              sample_dish=clean_text(best[r.id].name)[0] if r.id in best else None)
           for r in restaurants[:6]]

    # "Today's special" = the menu's own "(Special)" variants, picked by a seed that changes daily.
    specials = [d for d in dishes if d.name.endswith("(Special)")]
    seed = f"{date.today().isoformat()}|{city or ''}"
    specials.sort(key=lambda d: hashlib.sha256(f"{seed}|{d.id}".encode()).hexdigest())
    return Showcase(
        city=city, stats={"restaurants": len(restaurants), "dishes": len(dishes), "cuisines": len(by_cuisine)},
        categories=cats, trending=[_dish(d) for d in _distinct(dishes, 8)], top_restaurants=top,
        specials=[_dish(d) for d in _distinct(specials, 4)])
