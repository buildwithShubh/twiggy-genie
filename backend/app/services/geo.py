import math
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.app.config import get_settings

# Reference points used when a profile has no coordinates.
CITY_CENTRES = {
    "bengaluru": (12.9716, 77.5946), "mumbai": (19.0760, 72.8777), "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867), "chennai": (13.0827, 80.2707), "pune": (18.5204, 73.8567),
}
CITY_ALIASES = {"bangalore": "bengaluru", "bombay": "mumbai", "new delhi": "delhi", "madras": "chennai"}


def city_key(city: str | None) -> str:
    key = (city or "").strip().lower()
    return CITY_ALIASES.get(key, key)


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def user_location(user, city: str | None = None) -> tuple[float, float] | None:
    target = city_key(city or user.city)
    if target == city_key(user.city) and user.lat is not None and user.lng is not None:
        return (user.lat, user.lng)
    return CITY_CENTRES.get(target)


FAR_KM = 100.0


def delivery_origin(restaurant, location: tuple[float, float] | None) -> tuple[float, float]:
    """Where the rider is heading. Unknown address: assume the middle of the restaurant's own city."""
    return location or CITY_CENTRES.get(city_key(restaurant.city)) or (restaurant.lat, restaurant.lng)


def eta_minutes(prep_minutes: int, restaurant, location: tuple[float, float] | None) -> int:
    """Preparation time plus distance-based travel time. Always a number; see delivery_note for caveats."""
    distance = haversine_km(delivery_origin(restaurant, location), (restaurant.lat, restaurant.lng))
    return prep_minutes + math.ceil(distance / get_settings().rider_speed_kmph * 60)


def delivery_note(user, restaurant) -> str | None:
    """A non-blocking caveat about the delivery estimate, or None when it is reliable."""
    if city_key(user.city) not in CITY_CENTRES:
        return (f"We don't have map data for {user.city}, so the delivery time is estimated as if you were "
                f"in {restaurant.city}.")
    distance = haversine_km(delivery_origin(restaurant, user_location(user)), (restaurant.lat, restaurant.lng))
    if distance > FAR_KM:
        return (f"{restaurant.name} is in {restaurant.city}, about {round(distance)} km from {user.city}. "
                "The delivery time shown is a rough estimate.")
    return None


def within_open_hours(open_hours: str, now: datetime | None = None) -> bool:
    now = now or datetime.now(ZoneInfo(get_settings().timezone))
    start, end = (int(p[:2]) * 60 + int(p[3:]) for p in open_hours.split("-"))
    minute = now.hour * 60 + now.minute
    return start <= minute < end if start < end else minute >= start or minute < end
